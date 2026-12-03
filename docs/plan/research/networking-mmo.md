# Research: Networking, Replication, MMO Server Mesh, Determinism and Replay

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/networking-mmo.md) and [work packages](../work/networking-mmo.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W55.0/W55.1 (transport), W55.3 (real-time channel), W56.1 (replication design, Q56.1 to Q56.4), W57.0/W57.1 (server mesh, Q57.1, Q57.2) and W59.0/W59.1 (determinism, replay, Q59.1).

Skipped on purpose:

- W56.0 sync tiers: closed desk study, see [agent-sync exploration](../../architecture/agent-sync-exploration.md). Only used here as the frame that evidence is classified against.
- QUIC library choice (Q55.1) in depth: W55.0 does it. Only msquic's licence and datagram support are recorded.
- Floating-point determinism, RFC 9000/9001/9002/9113/9114/9147, Halo/Quake 3 recap: already in [research-runtime](../sources/research-runtime.md) (sections 3, 4, 6). Reused, not refetched.
- Per the owner ruling (Q55.2), web protocols (QUIC, HTTP/2, HTTP/3) are for OAuth, authentication and statistics only, never game-critical. They get one short area below.

Evidence quality warning: public MMO server-mesh material is mostly marketing or forum lore (SpatialOS, Star Citizen, "lock-free migration"). Verdicts there rest on a handful of primary sources and on older academic papers (2005 to 2014); no 2018+ peer-reviewed measurement of seamless multi-node handover under real load was found.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Real-time channel (W55.3) | netcode.io-style connect tokens + AEAD + replay window | QUIC datagrams as measured fallback | WebTransport for browser clients | raw DTLS stack for game state |
| Snapshot replication (W56.1/2) | acked-baseline delta, quantisation from schema, priority accumulator under byte budget | arithmetic coder after bit packing | state-sync (input+state, both simulate) for physics objects | 60 Hz full snapshots without delta |
| Interest management (W56.1) | replaceable policy with fixed-size interest set per client | attention-based sets (Donnybrook), aura | peer multicast trees | peer-to-peer topology |
| Prediction and lag compensation (W56.3) | Source-style interpolation + capped server rewind for hit tests | rollback of a local bubble (Rocket League style) | full-world rollback | lockstep for MMO scale |
| Server mesh, sharding (W57.0/1) | measure dynamic cell split vs ghost/overlap in a prototype | quadtree cells with load-driven split, Voronoi as alternative | cloud-native migration services (Tencent) | SpatialOS/Star Citizen marketing claims as evidence |
| Load shedding (Q57.1) | tick-rate degradation + admission limits (ruled) | time dilation per cell (EVE) | dilation only for time-bound load | dilating persistent timers |
| Determinism and replay (W59) | same-binary replay with per-tick state hash; record inputs and nondeterministic events | Overwatch-style replay-as-netcode-by-product | cross-machine scope (b) beyond action evaluation | cross-platform bit-exact |
| Web protocols (auth, stats) | HTTPS client via vetted lib | msquic (MIT) for HTTP/3 | HTTP/3 for asset fetch at scale | QUIC for game-critical state |

## Real-time channel and transport (Serves: W55.0, W55.1, W55.3, Q55.2)

- netcode 1.03 (Fiedler): connect token issued by the web backend over HTTPS, presented to the game server over UDP; private part encrypted with XChaCha20-Poly1305, per-connection keys derived with HChaCha20, packets ChaCha20-Poly1305 with the sequence number as nonce and a sliding receive window (about 256 entries) for replay protection; payload 1 to 1200 bytes; tokens single-use. This is exactly the design the work page's `RealtimeChannel` describes and it is small enough to port.
- Fits the ruling: HTTPS (auth) mints the token, UDP carries state. No QUIC dependency for game traffic.
- RFC 9221 QUIC datagrams: never retransmitted but ack-eliciting; subject to the connection's congestion controller (sender must delay or drop); cannot be fragmented, so capped by path MTU; no flow control. Consequence: a datagram channel inherits QUIC congestion pacing and TLS cost but gives no control over per-packet policy or priority, which snapshot budgets want. Measurable fallback, not a default.
- msquic: MIT, C, cross-platform with Windows-specific RSS and XDP support, RFC 9221 badge, active repository (about 4k commits), CII badge. Fits Q55.1 criteria on first read; maintenance cadence and release tags were not verified (page did not load releases).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| netcode STANDARD 1.03 [1] | 2020s, mas-bandwidth (BSD-3) | full | Should | Complete, reviewed connect-token + AEAD + replay-window spec for UDP game traffic |
| RFC 9221 [2] | 2022, IETF | full | Can | Datagrams under congestion control; fallback for restrictive networks |
| msquic [3] | ongoing, Microsoft (MIT) | abstract | Can | MIT, active, datagram support; only for auth/stats/asset side per Q55.2 |
| Fiedler, Reliable ordered messages / yojimbo [4] | repo, BSD | listed | Revisit | Pointer for reliable channel design on top of UDP; read in W55.3 |

## Snapshot replication and quantisation (Serves: W56.1, W56.2, Q56.1)

- Priority accumulator (Fiedler, State Synchronization): each object keeps a persistent float, current priority added per frame, objects sorted and packed until the byte budget is spent; sent objects reset to zero, skipped ones lead next packet; budget changeable at runtime. Example priorities from 1,000,000 (player) to 1 (resting). Setup: 901 cubes, 60 Hz, 256 kbit/s target; no hardware stated; no final bandwidth figure given in that article.
- Snapshot interpolation (Fiedler): 225 bits per cube, 900 cubes about 25 KB per snapshot, 11.6 Mbit/s at 60 pps, about 2 Mbit/s at 10 pps; interpolation delay of 3 send intervals survives two lost packets (350 ms at 10 pps, 150 ms at 30 pps, 85 ms at 60 pps). Hermite for position needs velocity; slerp suffices for orientation. Non-transferable to MMO content (cubes, one simulation), but the delay-versus-rate trade-off is generic.
- Delta against acked baseline plus smallest-three and bounded quantisation, numbers (17.4 Mbps to about 15 kbps idle, arithmetic coder about 25 percent better than bit packing): already in [research-runtime](../sources/research-runtime.md) (section 4), verified there.
- State synchronisation (input plus state in every packet, both sides simulate): needs both sides to quantise the full simulation state (4096 values/m for position vs 512 for snapshots) and is explicitly "approximate and lossy"; long loss bursts (about 1/4 s) diverge. Fits a small physics scene, not a replicated MMO world.
- UE5 Iris (docs, experimental): keeps a full quantised copy of replicated state, shared across connections to allow parallel work; filtering decides who, prioritisation decides order; dirty-state notification instead of polling. Designed from Fortnite (100 players per instance). No benchmarks and no delta compression described. Useful as a structural reference (quantise once, fan out), not as numbers.
- Unity Netcode for Entities: landing page only; server-authoritative with prediction on ECS; internals not read. Pointer.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Fiedler, State Synchronization [5] | 2015, gafferongames.com | full | Should | Priority accumulator under byte budget; matches `SnapshotEncoder` |
| Fiedler, Snapshot Interpolation [6] | 2014, gafferongames.com | full | Should | Quantifies interpolation delay vs send rate for T2/T3 tiers |
| Fiedler, Snapshot Compression [7] | 2015 (existing report) | full | Should | Acked-baseline delta, smallest-three, arithmetic coder (see research-runtime) |
| UE Iris docs [8] | UE 5.9, Epic | full | Can | Quantise once, share across connections; experimental, no numbers |
| Aldridge, Halo: Reach [9] | GDC 2011 | abstract | Revisit | Page has no abstract; open the slides in W56.1 before citing priority claims |
| Unity Netcode for Entities [10] | Unity docs | abstract | Ignore | Landing page only; no evidence read |

## Interest management (Serves: W56.1, W56.2)

- Donnybrook (Bharambe et al., SIGCOMM 2008): each player gets frequent updates (20/s) from only five other players chosen by an attention-based interest set, guidance (about 1/s) from all, so frequent-update volume grows linearly instead of quadratically; simulations up to 900 players, sensitivity tested to interest sets of 10. Peer-to-peer and 2008, so the topology does not transfer; the idea of a small fixed-size, attention-ranked set matches the T1 cap (Q56.4, 32) and hysteresis. Recorded from abstract/search level; body not opened (PDF fetch failed).
- Survey (González et al., 2021, arXiv): groups data distribution and filtering, resource balancing, prediction in networked virtual environments; useful as a map for later reading, not a design source.
- Primary modern evidence is thin: Iris filtering and the Boulanger 2006 / Colyseus entries (in research-runtime) are the only checked items.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Bharambe et al., Donnybrook [11] | 2008, SIGCOMM | abstract (via search summary) | Can | Fixed-size attention set bounds per-client bandwidth; P2P half is irrelevant |
| González et al., NVE survey [12] | 2021, arXiv (Multimedia Systems) | abstract | Can | Reading map for filtering, resource balancing, consistency |
| Boulanger, Colyseus (existing report) [13] | 2006 | listed in research-runtime | Revisit | Older; reopen only if overlap-zone design needs prior art |

## Prediction, reconciliation, lag compensation (Serves: W56.3, Q56.1, Q56.3)

- Rocket League (Cone, GDC 2018, slides): client sends input per physics frame, runs extra or fewer frames to keep the server's input buffer non-empty; server returns frame number and state; client reverts to that frame and re-simulates. Works because it is one small deterministic-enough Bullet world per match. Slide content known via search summary, body not read here.
- Lag compensation (Gambetta; derived from Valve's Source documentation): server stores timestamped history and evaluates a shot against the world as the shooter saw it; the victim pays (can be hit after taking cover). Matches the owner ruling "capped with a victim veto" in the topic page; Valve's own wiki returned 403, so the primary source stayed unread.
- Overwatch GDC 2017 (Ford, ECS and netcode): abstract says the netcode "leverages determinism" for responsiveness; the body (slides/video, marked free) was not opened.
- Fiedler: deterministic lockstep suits 2 to 4 players; snapshot interpolation suits higher counts and non-deterministic simulations.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Cone, Rocket League physics and networking [14] | GDC 2018 | listed | Can | Bubble rollback of a small local world matches T0/T1 resimulation; read slides before use |
| Ford, Overwatch gameplay architecture and netcode [15] | GDC 2017 | abstract | Revisit | Primary source for deterministic action evaluation; open in W56.1 (free content) |
| Gambetta, Lag compensation [16] | blog | abstract | Ignore (pointer) | Secondary explanation; use Valve's primary page when reachable |
| Valve, Source Multiplayer Networking [17] | wiki (2001 origin) | listed | Revisit | Primary for interpolation + rewind; 403 here, retry via browser |

## Server mesh, sharding, load shedding (Serves: W57.0, W57.1, Q57.1, Q57.2)

- Academic baseline: dynamic spatial partitioning with load balancing is well studied but old. Van Greunen and Engelbrecht (UMICTA 2014) compared quadtree and Voronoi partitioning in OverSim (simulation, not production): Voronoi spread load better, quadtree is cheaper to compute. Relevant because the world is already a quadtree over 256 m leaf cells; the cost of recomputing partitions favours keeping the quadtree and splitting or merging leaves.
- Chen et al. (Toronto, Amza group, "Locality Aware Dynamic Load Management", MMVE-era): hot-spot experiments with static vs dynamic partitioning and a "Spread" algorithm, focusing on the load versus inter-server communication trade-off. Body not read (PDF fetch returned binary), recorded from search description only.
- Zoneless load balancing (2020, ResearchGate listing): balances game-action load plus interest-management load; could not open. Pointer for Q57.1's "cooperative buffering nodes".
- EVE time dilation (CCP Veritas, 2011): node-level slowdown of the game clock; most combat load is clock-bound, so dilation reduces it proportionally; rejected alternatives were slowing physics only (5 to 10 percent of load) and scaling module cycle times; worked example for a 1600-pilot fight dilates to about 5 percent at warp-in and about 30 percent in the main fight; limits stated: not all load is time-bound, hard floor (10 percent in practice), timers like reinforcement should not dilate. Follow-up (per search summary): 45 minutes per day of dilated time across the universe, module response under one second in large fights. Authors' own shipped system; cooperative tasklet scheduler is not transferable, the clock-bound-load argument is.
- Tencent/JoyMaker Ragnarok Online 3 (GDC 2026): central AvatarService keeps player state continuous during dynamic migration, Kubernetes autoscaling. Abstract only; vendor talk, no numbers visible.
- Big Wars (Luo, GDC Online 2010): abstract names the two caps (server CPU simulation, sync bandwidth) for 256+ players. Old, abstract only.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| CCP Veritas, Introducing TiDi [18] | 2011, EVE devblog | full | Can | Authors' account; the time-bound-load argument informs Q57.1; ruling prefers tick degradation |
| Van Greunen, Engelbrecht [19] | 2014, UMICTA | abstract | Can | Quadtree vs Voronoi cost/balance trade-off; simulation only |
| Chen et al., locality-aware load mgmt [20] | Toronto | listed | Revisit | Hot-spot methodology to borrow for W57.0 measurements; read body first |
| Zoneless load balancing [21] | 2020 | listed | Revisit | Newest academic item found; verify before using |
| Tencent, Ragnarok Online 3 [22] | GDC 2026 | abstract | Revisit | Migration with central state service; revisit when W57.1 compares persistence options |
| Luo, Big Wars [23] | GDC Online 2010 | abstract | Ignore | Old, no content visible |
| SpatialOS, Star Citizen meshing (existing report) | marketing | listed | Ignore | Not evidence; see research-runtime |

## Determinism and replay (Serves: W59.0, W59.1, Q59.1)

- Overwatch replay (Orwig, GDC 2017, abstract): build replay alongside the network model, not after it; used for kill cam, Play of the Game and developer bug reproduction; generation within a hard deadline. Supports the work page's plan that replay doubles as netcode and test recorder. Body not read.
- Record and replay literature: Chen et al. (ACM CSUR 2015) taxonomy compares log size, record and replay slowdown, probe effect; Quinn and Alvaro (ACM Queue 2024, CACM 2025) argue to record only nondeterministic inputs and cover recent advances (GPU acceleration). Neither opened (ACM 403, survey listed only). Direct fit: Heliogrim's record of inputs, waitable completions and packets is the "record nondeterminism only" pattern.
- Floating-point determinism limits (Fiedler, verified in research-runtime section 6) and Rocket League's resim reliance back the scope split already ruled in Q59.1.
- Evidence gap: no measured cost of per-tick state hashing found.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Orwig, Replay technology in Overwatch [24] | GDC 2017 | abstract | Should | Same design stance as the work page: replay as by-product of the network model |
| Chen et al., Deterministic replay: a survey [25] | 2015, ACM CSUR | listed | Can | Taxonomy to frame the W59.1 record format; not opened |
| Quinn, Alvaro, Deterministic record-and-replay [26] | 2024, ACM Queue | listed | Can | Recent summary; 403 here |
| Fiedler, floating point determinism (existing report) | 2010 | full (existing) | Should | Same compiler, flags, ISA; basis of scope (a)/(b) |

## Web protocols for auth and statistics (Serves: Q55.1, Q55.2)

- Consistent with ruling: HTTPS mints the connect token in [1]; msquic would only enter for HTTP/3 services. RFC 9221 makes clear why game state should not depend on it (congestion-controlled, MTU-capped). No further research needed for this area.

## Tension with rulings

- Q56.2 expects dynamic cooperation of server nodes on hyper-cell regions; no checked source measures this in production. Closest items are 2005 to 2014 simulations and vendor talks, so W57.0 numbers will be the first real evidence; this does not contradict the ruling.
- Q57.1 prefers tick-rate degradation over time dilation; EVE is the only shipped dilation account and shows it works but only for clock-bound load and with a floor, so the baseline is consistent. Dilation stays an option, not a conflict.

## Gaps

- Valve Source networking wiki and ACM papers returned 403; Chen (Toronto), Donnybrook and Rocket League slides returned binary or were known only from search descriptions. Open them in a browser before any Should verdict leans on them.
- No primary measurement of seamless multi-node entity handover (duplicate-actor window, client hitch) at MMO scale; needs the W57.0 prototype.
- No source with bytes per entity at 10k to 100k entities; needs the W56.2 measurement.
- Mass-battle benchmarks (Q56.2) have no external reference; Overwatch and Halo slides unread.
- State-hash cost per tick unmeasured.

## Sources

1. Fiedler. netcode 1.03 STANDARD.md. mas-bandwidth. https://github.com/mas-bandwidth/netcode/blob/main/STANDARD.md (BSD-3-Clause per repository; licence file not read)
2. Pauly, Kinnear, Schinazi. RFC 9221 Unreliable Datagram Extension to QUIC. IETF, 2022. https://www.rfc-editor.org/rfc/rfc9221
3. Microsoft. msquic. https://github.com/microsoft/msquic (MIT)
4. Fiedler. yojimbo. https://github.com/mas-bandwidth/yojimbo (BSD-3-Clause)
5. Fiedler. State Synchronization. gafferongames.com, 2015. https://gafferongames.com/post/state_synchronization/
6. Fiedler. Snapshot Interpolation. gafferongames.com, 2014. https://gafferongames.com/post/snapshot_interpolation/
7. Fiedler. Snapshot Compression. 2015. https://gafferongames.com/post/snapshot_compression/ (see [research-runtime](../sources/research-runtime.md))
8. Epic Games. Introduction to Iris in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/introduction-to-iris-in-unreal-engine
9. Aldridge. I Shot You First: Networking the Gameplay of Halo: Reach. GDC 2011. https://gdcvault.com/play/1014346
10. Unity. Netcode for Entities manual. https://docs.unity3d.com/Packages/com.unity.netcode@1.3/manual/index.html
11. Bharambe, Douceur, Lorch, Moscibroda, Pang, Seshan, Zhuang. Donnybrook. SIGCOMM 2008. https://dl.acm.org/doi/10.1145/1402958.1403002
12. González, Boronat, Sapena, Pastor. Key Technologies for Networked Virtual Environments. arXiv 2102.09847, 2021. https://arxiv.org/abs/2102.09847
13. Boulanger et al. 2006 and Colyseus, NSDI 2006: see [research-runtime](../sources/research-runtime.md).
14. Cone. It IS Rocket Science! The Physics of Rocket League. GDC 2018. https://media.gdcvault.com/gdc2018/presentations/Cone_Jared_It_Is_Rocket.pdf
15. Ford. Overwatch Gameplay Architecture and Netcode. GDC 2017. https://www.gdcvault.com/play/1024001/Overwatch-Gameplay-Architecture-and-Netcode
16. Gambetta. Lag compensation. https://www.gabrielgambetta.com/lag-compensation.html (blog, pointer)
17. Valve. Source Multiplayer Networking. https://developer.valvesoftware.com/wiki/Source_Multiplayer_Networking
18. CCP Veritas. Introducing Time Dilation (TiDi). EVE Online devblog, 2011. https://www.eveonline.com/news/view/introducing-time-dilation-tidi
19. Van Greunen, Engelbrecht. A comparison of Quad-tree and Voronoi-based spatial partitioning for dynamic load balancing. UMICTA 2014. https://scholar.sun.ac.za/items/f91b1842-d61c-4830-8f87-69b9fa77ff28
20. Chen et al. Locality Aware Dynamic Load Management for Massively Multiplayer Games. Univ. Toronto. https://www.eecg.utoronto.ca/~amza/papers/f87-chen.pdf
21. Zoneless Load Balancing for Massively Multiplayer Online Games. 2020. https://www.researchgate.net/publication/348094175
22. Yang, Geng. Ragnarok Online 3: Elastic MMO Cloud Architecture. GDC 2026. https://gdcvault.com/play/1036032/-Ragnarok-Online-3-The
23. Luo. Big Wars: 256-Player Real-Time Multiplayer Server Architecture. GDC Online 2010. https://gdcvault.com/play/1013797/Big-Wars-256-Player-Real
24. Orwig. Replay Technology in Overwatch. GDC 2017. https://www.gdcvault.com/play/1024053/Replay-Technology-in-Overwatch-Kill
25. Chen, Zhang, Guo, Li, Wu, Chen. Deterministic replay: a survey. ACM Computing Surveys 48(2), 2015. https://dl.acm.org/doi/10.1145/2790077
26. Quinn, Alvaro. Deterministic Record-and-Replay. ACM Queue 22(4), 2024. https://dl.acm.org/doi/10.1145/3688088
