# Research: Audio

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/audio.md) and [work packages](../work/audio.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W38.0 (close the design: bank-compiled versus live split, Q38.1), W38.2/W38.3 (device, spatialiser), W38.4 (full DSP scope, banks, sends, in-bank delay compensation, Q38.3), W38.5/W38.6 (events, parameters, object-scoped states, Q38.4, bank streaming). Focus: spatialisation and HRTF, occlusion and propagation, voice management at MMO scale, codecs, mixer and DSP graph design, and vendorable licences.

Skipped on purpose: the DSP node set, domain tags and commutativity reordering (closed by the [runtime design](../../architecture/audio-runtime-design.md), headings and references skimmed only), the middleware feature inventory (FMOD, Wwise, Steam Audio) and the creative-tool survey, which already exist as [middleware](../../architecture/sources/audio-research-middleware.md), [tools and libraries](../../architecture/sources/audio-research-tools-libs.md) and [optimisation](../../architecture/sources/audio-research-optimisation.md). Those entries are reused here; "reused" evidence levels below are the levels recorded there (many of its items were search-snippet only, and are marked `listed` here accordingly). Editor graph UI (W38.7) is not covered.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Output and platform spatial | WASAPI shared event thread, stereo/5.1/7.1 mix we own | ISpatialAudioClient dynamic objects for a few hero sounds (128 on Windows Sonic/Atmos headphones) | Full object-based output once a bank layout exists | Rolling our own Atmos/DTS encoder |
| HRTF and binaural | Ambisonic bus (order 1 to 3) plus one binaural decode per listener; SOFA HRTF | Per-source HRTF for a small near-field set; Steam Audio as vendorable reference/library (Apache-2.0) | MagLS and time-aligned low-order decode (quality of low order) | Per-source HRTF for every voice |
| Occlusion and propagation | Geometric occlusion/transmission query on the shared bounds service; room/portal parametric reverb sends | Baked probe pathing and reverb (Steam Audio model) as cook data | Parametric wave coding (Project Acoustics style) as a bake option; neural RIR | Real-time ray-traced reflections on the client at MMO density; Project Acoustics runtime (archived, closed) |
| Voice management | Instance/voice split, audibility score, virtual voices with a live clock, per-category limits | Perceptual clustering into impostor voices for crowds; Overwatch-style importance scoring for dense combat | Server-assisted audibility (relevance) hints | Pure distance-only culling; hardware voice counts |
| Codecs | PCM and ADPCM for short SFX, Vorbis for medium assets/music, libopus for long VO/music; per-bank cook choice | Opus for voice chat (separate from bank assets) | DRED/ML features of Opus 1.5; AAC-class or proprietary codecs | Proprietary codecs (Bink Audio/RAD, platform HW codecs) |
| Mixer and DSP graph | Block-pull graph, bus tree with sends, per-bank compiled chains, latency report per node, in-bank PDC | Separate partitioned convolution for baked reverb buses | Cross-bank PDC (already deferred by ruling) | Plugin hosting (VST/CLAP) at runtime |
| Vendorable libraries | miniaudio (public domain/MIT-0) as reference or fallback device layer, libopus (BSD-3), libvorbis (BSD) | Steam Audio (Apache-2.0, core only) | stb_vorbis (public domain/MIT, unverified here) | SoLoud as base (dormant), Resonance Audio (archived), Wwise/FMOD (proprietary) |

## Output and platform spatial  (Serves: W38.2, W38.3)

- Microsoft Spatial Sound (`ISpatialAudioClient`) exposes a static bed up to 8.1.4.4 plus dynamic objects with positions. The platform does the headphone virtualisation (Windows Sonic, Dolby Atmos, DTS Headphone:X); the app keeps doppler, attenuation, occlusion and reverb.
- Object budgets (Windows build 22621+ docs): 128 dynamic objects for Windows Sonic, Dolby Atmos headphones and DTS Headphone:X; 20 for Dolby Atmos home theatre; 32 for DTS:X home theatre. The count is 0 when the user has not enabled spatial sound, so a fallback mix is mandatory.
- Docs list three integration patterns: 7.1.4 panners into a mastering voice, a parallel stereo plus 7.1.4 bed, and dynamic objects for hero voices only (opaque to the app mix). The first is the least disruptive.
- Measured numbers: none; limits are documented caps, not benchmarks. Platform spatial availability depends on user configuration, so a self-contained binaural path is still needed for default headphone users.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [1] Microsoft Spatial Sound for app developers | 2024, Microsoft Learn (page updated 2026-04) | full | Should | Defines the objects/bed model and limits for the planned 7.1.4 / Windows Sonic target |
| [2] miniaudio manual and CHANGES | 2026, project docs (reused) | listed | Can | Public-domain/MIT-0 reference for WASAPI flags (IAudioClient3 low-latency pitfall); we still write our own device thread |

## HRTF and binaural rendering  (Serves: W38.3, W38.4; Q38.1 multi-listener hook)

- Per-source binaural costs one HRTF filter pair per voice. An Ambisonic intermediate bus encodes each source with (N+1)^2 gains and does one binaural decode per listener, so HRTF cost is independent of source count (structural derivation in [reused optimisation notes](../../architecture/sources/audio-research-optimisation.md#hrtf-cost-reduction); not measured there).
- Steam Audio API: HRTF from a built-in default or SOFA file, nearest-neighbour (cheapest, audible switching on moving sources) or bilinear (4 directions, "significantly smoother"). Ambisonic encode, rotate, panning, binaural and decode effects exist as separate nodes, which maps onto the design's "spatialiser interface" hook.
- Low-order Ambisonic binaural decode is audibly poorer than high order; time-alignment and MagLS-style decoders (Zaunschirm et al., JASA 2018) are the known mitigations. Abstract-level evidence only.
- Opus 1.5 added 4th and 5th order Ambisonic coding in the codec, relevant only to stored Ambisonic beds.
- Resonance Audio (Apache-2.0, first-order Ambisonics, SADIE HRTF data) is archived since 2023-11-11 and Wwise is sunsetting its plug-in; usable as a code reading only.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [3] Steam Audio C API guide and HRTF docs | 2023-2026, Valve docs | full (guide), listed (HRTF page, via reuse) | Should | Reference semantics for SOFA, interpolation, Ambisonic nodes; Apache-2.0 |
| [4] Steam Audio repo and releases (v4.8.1) | 2026, GitHub | abstract | Can | Library option behind our spatialiser interface; maintained, small recent changes |
| [5] Zaunschirm, Schoerkhuber, Hoeldrich. Binaural rendering of Ambisonic signals by head-related impulse response time alignment | 2018, JASA 143(6) (via reuse) | listed | Revisit | Needed if order 1 to 2 is chosen for cost; evaluate in a listening spike |
| [6] Resonance Audio repo | archived 2023 | abstract | Ignore | Archived, VS2015-era build; use only as design reference |
| [7] Tsingos, Gallo, Drettakis. Perceptual audio rendering of complex virtual environments | 2004, SIGGRAPH (via reuse) | listed | Can | Classic basis for impostor clustering; modern successor is [8] |

## Occlusion, propagation and reverb  (Serves: W38.3, W38.6, `AudibilityQuery`, `ReverbRegionProvider`)

- Steam Audio: single-ray occlusion is cheap but jumps; transmission is a 3-band EQ on the occluded part; diffraction is delegated to baked pathing (probe-to-probe unoccluded paths rendered as an Ambisonic field, static geometry only, optional re-check against dynamic occluders). Real-time reflections trace e.g. 4096 rays and 16 bounces and are called "a significant CPU usage cost" by the vendor; baking uses e.g. 32768 rays and 64 bounces.
- A listener-centred reverb source makes real-time reflection cost independent of source count; probe batches are the load unit for baked data.
- Project Acoustics (Triton): wave simulation baked up to 500 Hz (2014), reduced to four perceptual parameters (direct loudness, early-reflection loudness, early decay, late reverb); about 100 us per source at runtime, maps under 54 MB, whole-game, on game thread with a 1 MB cache (2014 paper, UE3 era, numbers non-transferable). The 2018 directional follow-up adds arrival direction and diffraction through portals for roughly 100 MB on large scenes, with filtering cost "largely insensitive" to source count. Bake is cluster-class compute.
- The GitHub repo for Project Acoustics was archived 2024-07-01 and contains docs only, with plug-ins distributed as closed downloads. The technique is published; the product is not vendorable.
- Schissler and Manocha 2016 (4-core PC): occlusion-aware clustering cut 200 sources to 95 clusters (52 when clustered at the listener) in 0.2 ms; only paths with Doppler above 20 cents get interpolated delay lines. Sound propagation survey (Liu and Manocha, 2020) places wave, geometric and hybrid methods side by side; the neural RIR line (Listen2Scene, 2023; Manocha group dissertation 2024) is research-grade and found only through search.
- Server angle: audio is client-only per the topic page, so occlusion results used for gameplay hearing come from the shared bounds service; none of the sources address server-side audibility.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [3] Steam Audio guide (occlusion, pathing, baked reflections) | 2023-2026 | full | Should (occlusion/transmission model), Can (baked pathing) | Measurable, bounded cost knobs; bake data fits cook pipeline |
| [9] Raghuvanshi and Snyder. Parametric wave field coding | 2014, ACM TOG 33(4), SIGGRAPH (via reuse) | full (reuse notes) | Revisit | Best-evidenced bake format; needs cluster-scale wave solver we do not have |
| [10] Raghuvanshi and Snyder. Parametric directional coding | 2018, ACM TOG 37(4), SIGGRAPH | abstract | Revisit | Adds direction and portals; trigger is a measured need for baked acoustics |
| [11] Schissler and Manocha. Interactive sound propagation and rendering for large multi-source scenes | 2016, ACM TOG (via reuse) | full (reuse notes) | Can | Occlusion-aware clustering numbers and 20-cent Doppler rule are directly usable |
| [12] Liu and Manocha. Sound synthesis, propagation and rendering: a survey | 2020, arXiv 2011.05538 | abstract | Can | Orientation reading for wave versus geometric choice |
| [13] Microsoft Project Acoustics repo | archived 2024 | abstract | Ignore | Archived, closed binaries, no vendorable runtime |
| [14] Neural RIR line (Listen2Scene arXiv 2302.02809, Manocha dissertation arXiv 2409.15335) | 2023-2024 | listed | Revisit | Not game-shipped; revisit when a shipped engine adopts it |

## Voice management at MMO scale  (Serves: W38.3, W38.4, W38.6)

- Established structure (middleware docs, reused): logical instances are cheap and numerous; physical voices are budgeted and own decoder and graph state; a virtualiser maps one to the other each update. Unreal virtualisation modes (PlayWhenSilent, Restart, SeekRestart) and Wwise behaviours (continue, kill, send-to-virtual, elapsed-time resume) all need a per-instance clock that advances while virtual, which the design's `instance vs voice` split already provides.
- Wwise returns voices from virtual "from elapsed time" but notes it is not sample accurate; Wwise also removes voice state for music differently. These are vendor docs read via the reuse notes, not re-opened here.
- Perceptual culling and clustering: Tsingos et al. (2004) reported more than 10x the source count of contemporary hardware with limited quality loss; Moeck et al. (2007) rendered 1815 moving sources with about 12 clusters and 15% of frequency coefficients. Both are old but are the foundation of impostor voices; the modern re-validation is [11]. Both need per-asset spectral/loudness metadata, which the design's cook-time metadata slot reserves.
- Overwatch GDC 2016 talk (reported secondary: PC Gamer, The Sound Architect) replaced HDR mixing with an "importance system" for who is audible; the talk itself was not opened. A GDC search for MMO-specific voice budgeting returned nothing credible, so there is no shipped MMO evidence in this report.
- The MMO delta that none of the sources cover: dozens to hundreds of other-player emitters (footsteps, casts) in view. The design should plan on clustering plus a per-category limit rather than relying on distance culling alone; this is an inference, flagged as such.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [15] Unreal audio concurrency/virtualisation docs and Wwise voice docs | 2023-2025 (via reuse) | listed | Should | Converging vendor pattern for virtual voices and per-category limits |
| [7] Tsingos et al. | 2004 SIGGRAPH | listed | Can | Cluster to impostors under a fixed budget |
| [16] Moeck et al. Progressive perceptual audio rendering of complex scenes | 2007, I3D (via reuse) | listed | Revisit | 1815 sources at ~12 clusters; old hardware, check on current CPUs |
| [11] Schissler and Manocha | 2016 | full | Can | Occlusion-aware clustering |
| [17] Lawlor and Neumann. The Elusive Goal: Play by Sound | 2016, GDC | listed | Can | Importance-based prioritisation instead of HDR for dense combat |

## Codecs  (Serves: W38.4, W38.6 bank streaming, decoder pools)

- Reported relative CPU (Audiokinetic, via reuse, search-snippet level): Vorbis 1.5 to 3x ADPCM; Opus 5 to 10x ADPCM and 4 to 5x Wwise Vorbis (2018 note); advice to use Vorbis or ADPCM for sounds under 200 ms. FMOD docs: Windows CPU about 6.9% Vorbis, 3.1% FADPCM, 1.6% PCM for 64 voices (reused; hardware unspecified). Treat as direction only.
- Opus (RFC 6716, body of the first 100 kB read): modes SILK, hybrid, CELT; frame sizes 2.5 to 60 ms; algorithmic delay 5 to 65.2 ms; 6 to 510 kbit/s; decoder conformance is normative by reference code. After a seek a decoder should pre-roll at least 80 ms, so random-access and loop starts cost extra decode and a seek table.
- libopus licence: 3-clause BSD, with royalty-free patent grants from Xiph.Org/Broadcom and Microsoft that terminate on patent suits; `opusinfo` (tools) is GPLv2 and must not be borrowed. Opus 1.5 (2024-03) added deep-learning PLC and DRED (up to one second of redundancy in padding), better x86 AVX2/Arm Neon code, and 4th/5th order Ambisonics; the ML features target lossy-network voice, not bank assets.
- Heliogrim has Vorbis and FLAC importers and no Opus; the design wants Opus. Codec as an interface with per-bank cook choice and bounded decoder pools follows [reused optimisation notes](../../architecture/sources/audio-research-optimisation.md#2-codecs-and-decode-cost).
- Proprietary alternatives (Bink Audio/RAD, platform HW codecs) are out by the licence rule.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [18] RFC 6716. Definition of the Opus audio codec | 2012, IETF | abstract (first 100 kB) | Should | Normative spec; seek and pre-roll rules drive the seek-table design |
| [19] Opus licence page (opus-codec.org/license) | current | full | Should | BSD-3 plus royalty-free patent grants; vendorable |
| [20] Opus 1.5 release notes and xiph/opus repo | 2024 | abstract | Can | DRED and deep PLC matter only for voice chat; AVX2/Neon speed-ups are free |
| [21] Audiokinetic codec/CPU guidance, FMOD platform page (reuse) | 2018-2025 | listed | Can | Decode cost ordering for cook defaults; re-measure on own hardware |
| [22] libvorbis / stb_vorbis | project pages | listed | Should (libvorbis BSD), Revisit (stb_vorbis licence not re-read here) | Existing importer already handles Vorbis |

## Mixer and DSP graph design  (Serves: W38.1 to W38.4; Q38.1 split, Q38.3)

- Both reviewed open-source engines (miniaudio, SoLoud) take locks in the audio path (spinlocks, blocking detach, global mutex); the design's command-queue plus deferred-free approach is the stronger discipline. miniaudio's pull graph with scheduled node state and FL Patcher's typed audio/parameter/event ports with depth-column parallelism are the reuse candidates; FL-style latency compensation exists across the bus graph (reused tools notes).
- Triton and Steam Audio both reduce per-source convolution to per-source sends into shared buses (six canonical filters; listener-centred reverb), so "per-source sends to shared buses" is the primary scale mechanism. Partitioned convolution trades latency for per-sample cost (Triton, Schissler non-uniform partitioning); Wefers 2014 (RWTH dissertation) is the canonical text, not opened.
- Wwise buses reserve ducking and HDR for non-aux buses; the practical lesson is that sends and live ducking need an explicit "live" portion of the graph, which is the W38.0 split.
- Compiled graph versus live mixing: nothing in the sources reports a bank-compiled DSP graph as a shipped design. Closest are Wwise SoundBanks (compiled data plus live bus/RTPC) and MetaSounds (graph compiled per asset, reused notes), so the split proposed by the owner (compiled per-bank sound chains, live bus mixing, sends and parameter reaction) matches the shipping pattern of fixed per-sound structure plus live parameters.
- Latency per node and within-bank compensation is standard in DAWs (FL Studio PDC, reused); no game source shows cross-bank compensation, consistent with the deferral.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [2] miniaudio manual | 2026 (reuse) | listed | Can | Node-graph and device flag reference |
| [23] SoLoud docs and repo | 2020 release, commits 2024 (reuse) | listed | Ignore | Dormant, locks in audio path; only voice-group idea worth borrowing |
| [24] Audiokinetic Wwise docs (busses, virtual voices, SoundBanks) | 2025.1 (reuse) | listed | Should | Closest shipped model for bank structure plus live buses |
| [25] Unreal MetaSounds docs | UE5 (reuse) | listed | Can | Compiled graph per asset with parameter inputs |
| [26] Wefers. Partitioned convolution algorithms for real-time auralization | 2015, RWTH dissertation (reuse) | listed | Can | Needed if convolution reverb buses are added |

## Tension with rulings

- Within-bank delay compensation only (Q38.3): consistent. Parallel-bus comb filtering is the only risk the sources imply, and the rulings already name it as the trigger.
- Bank-compiled versus live: no tension. The sources suggest the live part needs at least sends, ducking and listener-dependent spatial state; W38.0 should state these explicitly.
- Events plus parameters plus object-scoped states (Q38.4): consistent with a Wwise-like reduced set. Wwise game-sync inheritance across owners is deliberately out, per ruling.
- Ruling "audio client-only, server never evaluates DSP": no evidence against it. No source covers server-side audibility, so the shared bounds service is untested for this use.

## Gaps

- No shipped MMO-scale voice management source found; the GDC Overwatch talk was only seen second-hand. A GDC Vault or Wwise-user-conference source on high-concurrency audio would close this.
- Codec CPU numbers are vendor search-snippet level and from older hardware; need an own measurement on a Release or RelWithDebInfo build, per the project's measuring rule.
- Steam Audio third-party licences (Embree, Radeon Rays, SOFA/mysofa, FFT library) were not checked; the repo licence is Apache-2.0 but NOTICE files must be read before vendoring.
- stb_vorbis licence (stated in the file header) could not be fetched (HTTP 503).
- Zaunschirm 2018, Wefers 2014, Moeck 2007 and Tsingos 2004 were not opened; verify before any Should.
- ACM DL pages for Raghuvanshi 2014/2018 and Schissler 2016 were read through reuse or the MSR abstract; the 2020 reciprocal wave field coding paper (Chaitanya et al.) was not read.
- Needs a listening spike: Ambisonic order 1 vs 2 vs 3 binaural decode against per-source HRTF, on the project's chosen HRTF set.

## Sources

1. Microsoft. Spatial Sound for app developers (Windows, Xbox, HoloLens 2). Microsoft Learn, updated 2026-04. https://learn.microsoft.com/en-us/windows/win32/coreaudio/spatial-sound
2. Reed, D. miniaudio. https://github.com/mackron/miniaudio and https://miniaud.io/docs/manual/index.html (public domain or MIT-0)
3. Valve. Steam Audio C API guide. https://valvesoftware.github.io/steam-audio/doc/capi/guide.html (Apache-2.0)
4. Valve. Steam Audio repository and releases. https://github.com/ValveSoftware/steam-audio/releases (Apache-2.0, LICENSE.md checked; bundled third-party not checked)
5. Zaunschirm, Schoerkhuber, Hoeldrich. Binaural rendering of Ambisonic signals by HRIR time alignment. JASA 143(6), 2018. (listed)
6. Resonance Audio. https://github.com/resonance-audio/resonance-audio (Apache-2.0, archived 2023-11-11)
7. Tsingos, Gallo, Drettakis. Perceptual audio rendering of complex virtual environments. SIGGRAPH 2004. (listed)
8. See [11].
9. Raghuvanshi, Snyder. Parametric wave field coding for precomputed sound propagation. ACM TOG 33(4), SIGGRAPH 2014. Evidence via [optimisation notes](../../architecture/sources/audio-research-optimisation.md#baked-wave-acoustics--microsoft-triton--project-acoustics-fetched).
10. Raghuvanshi, Snyder. Parametric directional coding for precomputed sound propagation. ACM TOG 37(4), SIGGRAPH 2018. https://www.microsoft.com/en-us/research/publication/parametric-directional-coding-for-precomputed-sound-propagation/
11. Schissler, Manocha. Interactive sound propagation and rendering for large multi-source scenes. ACM TOG, 2016. (via reuse)
12. Liu, Manocha. Sound synthesis, propagation, and rendering: a survey. arXiv 2011.05538, 2020. https://arxiv.org/abs/2011.05538 (CC BY 4.0)
13. Microsoft. Project Acoustics repository. https://github.com/microsoft/ProjectAcoustics (docs CC BY 4.0, code MIT, archived 2024-07-01; engine closed)
14. Listen2Scene arXiv 2302.02809 (2023); Efficient learning-based sound propagation, arXiv 2409.15335 (2024). (listed, via search)
15. Epic Games, Unreal audio concurrency docs; Audiokinetic, managing priority and virtual voices. Via [middleware notes](../../architecture/sources/audio-research-middleware.md).
16. Moeck et al. Progressive perceptual audio rendering of complex scenes. I3D 2007. (listed)
17. Lawlor, Neumann. The Elusive Goal: Play by Sound. GDC 2016. (listed; seen via press coverage only)
18. Valin, Vos, Terriberry. RFC 6716, Definition of the Opus Audio Codec. IETF, 2012. https://www.rfc-editor.org/rfc/rfc6716
19. Opus licence. https://opus-codec.org/license/ (BSD-3, royalty-free patent grants)
20. Xiph. Opus 1.5 release and repository. https://opus-codec.org/release/stable/2024/03/04/libopus-1_5.html and https://github.com/xiph/opus
21. Audiokinetic codec guidance and FMOD Windows platform page. Via [optimisation notes](../../architecture/sources/audio-research-optimisation.md#2-codecs-and-decode-cost).
22. Xiph libvorbis (BSD); Barrett, stb_vorbis (header licence not re-read).
23. Komppa. SoLoud. https://github.com/jarikomppa/soloud (zlib/libpng, with some bundled public-domain parts)
24. Audiokinetic. Wwise documentation 2025.1. Via [middleware notes](../../architecture/sources/audio-research-middleware.md).
25. Epic Games. MetaSounds documentation. Via [optimisation notes](../../architecture/sources/audio-research-optimisation.md#unreal-metasounds-ue-docs-fetched).
26. Wefers. Partitioned convolution algorithms for real-time auralization. RWTH Aachen dissertation, 2014/2015. (listed)
