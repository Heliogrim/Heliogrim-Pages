# NPC Brain Tick (Exploration)

**Status**: exploration, written 2026-12-07. Nothing here is decided. It is the "deeper discussion" the owner asked for when ruling that the brain ticks before physics by default, with after physics as an opt-in per brain (logic-graphs call 2, owner-decisions 15, 16, 33, 31, 2026-12-05). Options and a recommendation per point; the owner walks through them one by one.

**Related**: [engine loop](../engine-loop/engine-loop-exploration.md) (5.1, 5.2k, 5.2l), [task graph](../concurrency-fibers/task-graph-design.md) 8.1 and 8.2, [reactor design](reactor-design.md) and the [reactors](../../systems/reactors/index.md) system page, [agent sync](../networking-mmo/agent-sync-exploration.md), [navigation](../navigation/navigation-exploration.md), [worker policy](../concurrency-fibers/worker-policy-design.md), the editor's [logic graphs](../editor-ui/editor-tools-exploration.md#4-logic-graphs). Where this page and an accepted page disagree, the accepted page wins (precedence in the [decision register](../../decisions/index.md)); conflicts found are listed in section 9.

## 1. What is already ruled

This page builds on these and does not reopen them:

| Ruling | Where |
|---|---|
| A private `Brain` component runs a behaviour tree (BT) and a gameplay state machine (SM), sharing one blackboard and one debugger. StateTree-style hybrid later, utility selector later | logic-graphs notes, owner 2026-12-05 |
| The brain ticks before physics by default; after physics is an opt-in per brain | same |
| Events reach the blackboard through an engine reactor; effects leave as sends | logic-graphs calls |
| BT debug history: 10 s server-side ring buffer, recorded only while a BT tab watches the actor | same |
| Brains and reactor steps read other actors only through `ActorView` (shared fields, stage-start state); writes go only through send, accumulate or call | [reactor design](reactor-design.md) 4.1 |
| Sends of a stage apply at its barrier; the next stage sees them | reactor design 4.7 |
| Animation parameters written after A1 take effect next step | engine loop 5.2l, consequence 1 |
| Load degrades rates first, then step rate, then (opt-in) time dilation | reactor design 4.12 |
| AI decisions go out as scheduled actions with a start tick; NPC reaction time is a design value that partly hides the network | agent sync 3, 7 |
| "Service" names only parts detached from the loop; in-loop systems are `...SceneSystem` | owner |

## 2. The step, seen from a brain

The step graph of task graph 8.1, cut down to what a brain touches. `B` marks where a brain may run.

```hg-diagram
flowchart TB
  NR["NetReceive<br/>remote inputs, action events"] --> T1
  T1["ActorTickPrePhysics<br/>B: default brain tick"] --> R1["ActorReactPrePhysics<br/>barrier: sends applied"]
  R1 --> SB1["SceneBroadcast/Update PrePhysics"]
  SB1 --> A1["A1 AnimationEvaluate<br/>reads animation parameters"]
  A1 --> C1["C1 CharacterMove<br/>reads desired velocity"]
  C1 --> PF["PhysicsInputFlush"] --> PT["PhysicsTick"] --> RB["PhysicsReadback"]
  RB --> A23["A2 Override, A3 SocketSync"] --> SS["SpatialSceneSystemUpdate"]
  SS --> EV["ActorPhysicsEvents<br/>contact handlers"]
  EV --> R2["ActorReactPhysicsEvents"]
  R2 --> T2["ActorTickPostPhysics<br/>B: opt-in brain tick"]
  T2 --> R3["ActorReactPostPhysics<br/>engine reactor drains events into blackboards"]
  R3 --> SB2["SceneBroadcast/Update PostPhysics"] --> NP["NetworkReplicaPatch<br/>ActionOutbox flushed"]
```

The key observation for point 1 follows from this graph. Take a hit in step `s`:

| Output of the reaction | Pre-physics brain in step `s+1` | Post-physics brain in step `s` | Same? |
|---|---|---|---|
| Animation parameter (flinch, parry pose) | A1 of `s+1` reads it | A1 of `s+1` reads it (5.2l consequence 1) | yes |
| Impulse or kinematic target | input flush of `s+1` | input flush of `s+1` (5.2k) | yes |
| Desired velocity for C1 | C1 of `s+1` | C1 of `s+1` | yes |
| `ActorView` reads of others | stage start of `s+1`: settled world of `s` plus the pre-physics barrier | settled world of `s` | almost |
| Send to another actor | applied at `ActorReactPrePhysics` of `s+1` | applied at `ActorReactPostPhysics` of `s` | one step earlier post-physics |
| Action event to clients (`network::ActionOutbox`) | flushed in `s+1` | flushed in `s` | one step earlier post-physics |

So "pre-physics runs one frame late" is true only for sends and for network action events. Everything that shows in the pose or the simulation lands in the same step either way. This is reasoning from the accepted slots, not a measurement.

## 3. Point 1: reaction latency

**Problem.** A guard is hit, a player swings at an NPC that can parry, a driver AI sees a car cut in. Does the brain react soon enough, and does the post-physics opt-in cover the rest?

Section 2 shows that the visible reaction (pose, motion) has the same latency in both slots: one step, fixed by A1 running before physics. The post-physics opt-in gains one step only for sends and action events. At a 30 Hz server step that is 33 ms. In agent sync terms, an NPC parry is an action event with a start tick `t + d`; one step less is one step more of `d` budget, or a shorter visible telegraph.

What a same-step reaction would need: the brain re-ticks after the event stage and before A1 of the same step. A1 has already run then, so the pose cannot change in step `s` without re-evaluating animation, which 5.2l rejected. A same-step pose change is not on offer under any option below.

| Option | What it is | Gain | Cost |
|---|---|---|---|
| **1A Pre-physics only, post-physics opt-in (as ruled)** | Brain ticks once per due step in its slot | Simple; one tick per brain per step | Sends and action events of a post-physics reaction leave one step later if the brain stays pre-physics |
| **1B Reflex reactors** | Urgent reactions (hit flinch, stagger, parry trigger, "brake") are reactors on the brain's private components, mounted in `ActorReactPhysicsEvents`. They take an `Inbox<Hit>`, set an animation parameter or a blackboard flag, and may emit an action event. The BT sees the flag at its next tick and decides the rest (retreat, counter) | The reaction leaves in step `s` (sends, action events) without moving the whole brain; no latent state needed in the reflex | One more authoring place; reflexes must stay short (reactors have no running work, reactor design 4.5). The BT must respect what the reflex started (a reflex sets a "busy until" key) |
| **1C Event-driven brain re-tick** | A brain with a pending urgent message ticks again in `ActorTickPostPhysics` of the same step, besides its normal slot | Full BT logic reacts in step `s` | Two ticks per step for busy brains; the BT can be in the middle of a latent task; the debugger shows two ticks per step; doubles worst-case cost exactly in combat, when budgets are tightest |
| **1D Move all brains post-physics** | Flip the default | Every send one step earlier | Reverses the ruling; post-physics is the most crowded stage (handlers, notifies, gameplay ticks) |

Vehicles: a driver brain sets a goal (lane, target speed). Steering at step rate belongs to the vehicle controller, which runs every step before the tick like C1 does. Braking for an obstacle is a controller rule or a reflex, not a BT tick. Physics-rate control in a BT would be wrong whichever slot it uses.

**Recommendation: 1A plus 1B.** Keep the ruled default and the opt-in; add reflex reactors as the stock way to react within the step. Reason: the pose cannot react faster in any slot, so the only gain left is sends and action events, and a reflex gets that gain for the few reactions that need it without ticking a whole tree twice. The post-physics opt-in stays for brains whose normal decisions are mostly sends (a boss that answers player actions with scheduled actions).

**Depends on.** Reactor design 4.5 (reactors may write the subject's private components), 4.7 (barrier order), 4.6 (wake by message); engine loop 5.2l consequence 1; agent sync 3 (action start tick).

## 4. Point 2: tick rate and scale

**Problem.** An MMO server node may hold thousands of NPCs. Ticking every BT every step wastes most of the work: a guard on patrol decides nothing new for seconds. Under load the node must stay inside its step budget without starving any brain for long.

Prior art: Unreal's BT is event-driven "to avoid doing unnecessary work every frame" and decorators observe blackboard keys instead of re-polling. UE 5.6 StateTree adds a scheduled tick: a tree ticks only when a task needs it, an event arrives or a delay ends, and sleeping trees wake on activity. Mass StateTree ticks an entity only when signalled, and Mass LOD sets per-LOD tick rates and spreads the first update over the rate period. Crysis 2's tactical queries were time-sliced against a per-frame budget (Jack, Game AI Pro ch. 26). Sources in section 10.

The parts, each with its options:

**2.1 When does a brain tick at all.**

| Option | What | Cost |
|---|---|---|
| A Every step | Simple, predictable | Linear in NPC count; most ticks decide nothing |
| B **Scheduled: the brain asks for its next tick** | After each tick the BT reports `sleep`, `everyStep` or `after(dt)`, derived from the running nodes (a running "Wait 3 s" asks for 3 s; a task with no tick asks for sleep). Wake reasons: a message in its inbox (drained by the engine reactor), a watched blackboard key changed (decorator observer), the timer, or the debugger | One wake check per message and key write; tasks must say whether they tick |
| C Event-only | Ticks only on messages | Timed behaviour needs timer messages; easy to stall |

**2.2 How often at most (rate tiers).** A due brain still ticks at most at its tier's rate.

| Option | What | Cost |
|---|---|---|
| A One rate | | No saving for distant NPCs |
| B **Relevance tiers, shared with sync tiers** | Reuse the reactor rate tiers (reactor design 4.6: one tier per space, due lists inside a near space). Brain tier follows the strongest agent-sync tier any client holds for the NPC: T1 engaged every step, T2 perceptive every 2nd to 4th step, T3 distant about 1 Hz, T4 no client: coarse (several seconds) or a simplified "offscreen" behaviour | Tier changes need hysteresis (already in agent sync 4); single-player uses the camera as the one client |
| C LOD by cost of unrealism (LOD Trader, Sunshine-Hill, Game AI Pro ch. on AI LOD) | Pick each agent's LOD to minimise expected visible breakdowns under a budget | Strong, but a research project; later if B shows visible artefacts |

**2.3 Spreading (time-slicing across steps).** Brains of one tier and rate `n` tick in phase `hash(uid) mod n`, so a tier at 1/4 rate costs a quarter per step instead of all at once every fourth step. New brains start at a random phase in the period (UE Mass `bSpreadFirstSimulationUpdate` does the same). Cost: none worth naming. Alternative: a round-robin cursor, which bunches after mass spawns.

**2.4 Budget per step and overrun.**

| Option | What happens on overrun | Determinism | Starvation |
|---|---|---|---|
| A No budget | The step runs long; reactor design 4.12 lowers step rate | yes | none |
| B Wall-time budget, cut off mid-stage | Brains not reached wait for the next step | **no**: which brains ran depends on timing | needs ageing |
| C **Counted budget, set between steps** | Each brain tick has a cost in counted units (node visits, plus a fixed weight per latent request). Due brains are ordered by (tier, waited steps, uid). The stage admits brains until the unit budget is used; the rest are deferred to the next step and keep their place. A per-node controller (reactor design 4.12) turns measured wall time into the next step's unit budget, with hysteresis | yes, given the recorded budget per step | a deferred brain gains one "waited" credit per step; any brain that has waited its tier's `maxDefer` (starting point 4 steps) is admitted first, before the budget applies |
| D Degrade instead of defer | Over budget, brains drop one tier (cheaper behaviour, lower rate) | yes | none, but behaviour changes |

What never happens on overrun: messages are not dropped (they wait in the inbox, as reactor records wait), latent requests already sent keep running, reflexes (1B) are reactors and are not deferred.

**Recommendation: 2.1B scheduled ticks, 2.2B relevance tiers shared with sync tiers, 2.3 phase spreading, 2.4C counted budget with a deferral cap, and 2.4D as the controller's second lever.** Reason: sleeping removes most ticks without any quality loss; tiers cut the rest where nobody looks; counting units instead of reading the clock keeps the step reproducible for replays and the debugger; the cap bounds how late any brain can be. The order of levers matches reactor design 4.12 (rates first, then step rate).

Rough scale (estimate, not measured): 5,000 NPCs on a node, 5 % engaged (250 every step), 30 % perceptive at 1/3 rate (500 per step), the rest asleep or at 1 Hz (about 120 per step at 30 Hz): about 900 ticks per step. At 2 to 5 µs per tick that is 2 to 4.5 ms of worker time, under 0.5 ms wall on 12 workers. The per-tick cost is the number to measure first.

**Depends on.** Reactor design 4.6 (due lists, rates per space), 4.12 (load controller); agent sync 4 (tiers, hysteresis); worker policy (no spinning; deferred work does not keep workers awake).

## 5. Point 3: where brains run

**Problem.** The same game runs as a dedicated server with clients, a listen server, and single-player with no server. Which machines run brains, and for what?

| Option | What | Gain | Cost |
|---|---|---|---|
| **3A Server authority only** | Brains run where the NPC is simulated with authority. Clients get scheduled action events, intents (path segment, target, speed) and poses per agent sync | One truth; no brain desync; agent sync already plans for it (W37.1 replicates intent) | Clients show no AI decision before it arrives; covered by action start ticks |
| 3B Plus client-only brains for local actors | Actors that exist only on a client (birds, ambient crowds without gameplay, menu scenes) run a brain locally; they never replicate | Cheap ambience, no bandwidth | Must be marked client-local; they may not affect gameplay state |
| 3C Client-side brain prediction for T1 NPCs | The client runs the NPC's BT ahead to guess its next action | Could hide `RTT/2 + d` | BTs read world state the client does not have; mispredicted decisions look worse than late ones; agent sync section 3 already hides latency by design |
| 3D Brain on the client for presentation choices | The server decides "attack"; the client's brain picks the cosmetic variant (bark line, look-at, idle fidget) | Saves server work and bandwidth | Two brains per NPC; the cosmetic choice must not leak into gameplay; can be a separate presentation graph later |

Single-player: the game runs as its own authority in-process, so 3A applies unchanged: the brain runs locally, the outbox has no clients, and relevance tiers use the local camera as the only viewer. A listen server is the same plus clients. No second code path.

**Recommendation: 3A, plus 3B for client-local actors.** Keep 3D as a later presentation feature, not a brain. Reason: agent sync already rejected whole-simulation prediction and made action events the client contract; a brain that runs only with authority keeps one code path for server, listen server and single-player.

**Depends on.** Agent sync 3, 4, 7 (action events, tiers, W37.1 intent); reactor design 4.13 (authority is local to one node).

## 6. Point 4: parallelism, determinism and waiting

**Problem.** Brains run as parallel tick work on fibers. In what order, with what result for replays and debugging, and how does a BT wait for a path, a perception result or an animation without blocking a worker?

**6.1 Parallelism and order.** A brain tick is a tick: it writes its own private state (blackboard, BT node state, SM state), reads others through `ActorView` at stage start, and affects others by send. No order between brain ticks is promised (actor system 8.4, reactor design 2), and none is needed: reads are frozen, writes are own state or records sorted at the barrier. Batching suggestion: the stage groups due brains by BT asset so one interpreter walks one asset's node array over many blackboards (data-oriented, as Mass does by chunk). This is an implementation choice, not an order.

**6.2 Determinism.** A brain tick is a pure function of (blackboard, BT and SM state, inbox records, `ActorView` reads, step time, its RNG stream). With 2.4C the set of brains that tick in a step is a function of recorded inputs too.

| Option | What | Cost |
|---|---|---|
| A No determinism | Replays and the debugger record outputs only | A bug seen once cannot be re-run |
| B **Same input, same result on one build** | Per-actor RNG stream seeded from the uid and step (agent sync uses per-entity streams); counted budgets (2.4C); results of async requests delivered at a fixed stage in a sorted order (6.3); no wall-clock reads in BT nodes | Node authors must use the step clock and the brain's RNG; a debug check can flag wall-clock calls in BT tasks |
| C Bit-exact across platforms | As B plus cross-platform float rules | Not required: agent sync needs determinism only for action evaluation |

**6.3 Waiting without blocking.**

| Option | What | Cost |
|---|---|---|
| A Fiber suspends inside the tick (`co_await` path) | Code reads like a straight line | The tick stage cannot end while a fiber waits; a slow path query would hold the step barrier. Ruled out for anything that may take longer than the stage |
| B **Latent BT node state** | A task issues a request, stores the ticket in its node state, returns `Running` and asks to sleep. The request runs elsewhere. Its result arrives as a message to the brain, drained into the blackboard by the engine reactor; the message wakes the brain (2.1B), and the task reads the result at its next tick. Unreal's latent tasks (`InProgress`, then finish) work the same way | Results land at the earliest in the next step; the task must handle "result for an old ticket" (it was aborted) by ticket compare |
| C Callback into the BT on completion | The completing system calls the brain | Writes another actor's private state from outside its tick; breaks the ruled write rule |

Per request kind, under B:

| Request | Runs where | Result delivered |
|---|---|---|
| Path | Navigation queue; sliced queries on Background-lane fibers with an iteration budget per step (navigation 5: 64 iterations per slice in the spike); one query object per worker | A message at `ActorReactPostPhysics` of the step it completes, sorted by requester handle |
| Perception | `PerceptionSceneSystem` stage (section 7) | Stimulus messages at `ActorReactPostPhysics` |
| Animation slot (montage, action) | The brain sets parameters or schedules an action; A1 plays it | Animation notifies (5.2l consequence 3) reach the actor at the start of its post-physics tick; the engine reactor forwards "started", "hit window", "ended" to the brain inbox |
| Spatial query, line of sight | Inline in the tick, against the spatial scene system (reactor design 4.8) | Immediate; no latency |

**Recommendation: 6.1 tick semantics with batching by asset, 6.2B, 6.3B.** Reason: latent node state is the only option that never holds a barrier and never writes another actor's private state; it matches the ruled "events reach the blackboard through an engine reactor" path, so one mechanism serves physics events, path results, perception and animation.

**Depends on.** Reactor design 4.1, 4.4 (sorted inboxes), 4.8 (queries); worker policy (fiber park and lanes); navigation 5 and 7 (query objects per worker, budgeted updates); engine loop 5.2l (notifies).

## 7. Point 5: placement in the W02.11 frame

**Problem.** Which stage hosts brains, which graph (step or frame), and where do perception, navigation, animation and physics events sit relative to them?

**7.1 Brain stage.**

| Option | What | Cost |
|---|---|---|
| A Brain ticks are ordinary component ticks in `ActorTickPrePhysics` | No new stage | No place for brain-specific scheduling (due lists, budget, batching by asset) |
| B **A `BrainSceneSystem` scheduler that fans out inside `ActorTickPrePhysics`** (and inside `ActorTickPostPhysics` for opt-in brains) | It owns due lists, tiers, phase spreading and the counted budget; the tick stage asks it for this step's brains and runs them beside the other ticks. Same declared sets as the tick stage; no new edge | One more scene system; its state is read-only during the stage and updated at the barrier |
| C A separate stage before `ActorTickPrePhysics` | Brains before gameplay ticks | Brain sends would need their own barrier before the gameplay tick sees them; one more barrier per step |
| D Frame graph (once per frame) | Brains at frame rate | Brain output would miss steps in catch-up mode; brains must stay on the simulation clock like animation (5.2l consequence 2) |

**7.2 Neighbours.**

| System | Placement (proposal) | Why |
|---|---|---|
| Perception | `PerceptionSceneSystem` stage in the step graph after `SpatialSceneSystemUpdate`; reads `scene::SpatialSceneSystem` and `physics::PhysicsSceneSystem` (line of sight), writes its own key `ai::PerceptionStimuli`. Time-sliced by the same tiers (sight checks for far NPCs every few steps). Its stimuli are drained into blackboards at `ActorReactPostPhysics` | Sees the settled world of the step; no `acs::Registry` write, so the builder may run it beside `ActorPhysicsEvents` |
| Navigation | Path queue key `ai::PathRequests`, written by brain ticks through a send-like call; solved off the critical lane; results drained at `ActorReactPostPhysics`. Path following and steering are not the brain: a locomotion component writes desired velocity each step before C1 | Long work stays off the step chain; steering must run every step even when the brain sleeps |
| Animation | Brain writes parameters and schedules actions in its tick; A1 reads them in the same step (pre-physics) or the next (post-physics opt-in); notifies come back through the inbox | Accepted slots of 5.2l |
| Physics events | Contact handlers in `ActorPhysicsEvents` send messages; reflex reactors (1B) react in `ActorReactPhysicsEvents`; the engine reactor drains the rest into blackboards | Ruled event path; reactor design 5 note: no reactor stage reads `physics::PhysicsEvents` directly |
| Network | Action events go to `network::ActionOutbox` from brain ticks and reflexes; flushed in the step | Agent sync 7 |

**Recommendation: 7.1B, step graph, with the neighbours as in 7.2.** Reason: it keeps the ruled slot and the ruled barriers, adds no edge to the 8.1 chain, and gives scheduling a home that is not the gameplay tick. Perception and path work are separate keys so they can leave the critical chain later.

**Depends on.** Task graph 8.1 (stage rows and keys), 8.2 (`ActorPhysicsEvents` dispatch); reactor design 4.7, 5; engine loop 5.1d (step graph), 5.2l.

## 8. Editor: BT debugger and tick history

- **What a tick records** (only for watched brains; the "watched" flag is one sparse-set lookup per tick): step number, wake reason (message, key, timer, debugger), active node path, node results, blackboard deltas, inbox records consumed (with their cause from the reactor trace, reactor design 4.4), requests issued and their tickets, counted cost, and whether the tick was deferred and for how many steps.
- **Where.** Per-worker record buffers, merged at the barrier into the brain's 10 s ring buffer on the server. The editor pulls the ring over the debug channel on the frame graph, never inside the step.
- **Sleeping brains** show as gaps in the ticks drawer, labelled with what they wait for ("asleep: path ticket 42", "until 12.4 s"). Without this, a sleeping brain looks frozen.
- **Reflexes** (1B) appear on their own lane in the drawer, so a flinch the BT did not decide is still visible.
- **Debugger as a wake reason.** Opening a tab does not force ticks; pausing at a breakpoint holds the brain's next tick only (the server keeps stepping), as the logic-graphs screen A shows.
- **Beyond 10 s.** With 6.2B a recorded server replay can re-run any brain's history; whole-world recording stays with the replay system, as ruled.

## 9. Conflicts with accepted pages

- **None found that contradict a ruling.** Two gaps to note:
  1. The logic-graphs call says the engine reactor drains events "into the blackboard for the next tick". For a post-physics opt-in brain, the next reactor stage after its tick is `ActorReactPostPhysics` of the same step, so events from the event stage are drained by `ActorReactPhysicsEvents` first. This holds as written; it only means post-physics brains see this step's contacts and pre-physics brains see them one step later.
  2. Remote player actions arrive at `NetReceive`, before `ActorTickPrePhysics`. No barrier sits between them, so a message from the network reaches the blackboard only at `ActorReactPrePhysics`, after the brain ticked. A parry decision against a player's swing therefore loses one step unless `NetReceive` applies its records itself (a barrier after receive) or a reflex handles it. This is open for the networking design (W56.1); listed as question 1 below.

## 10. Sources

Evidence labels: [docs] official documentation or API reference read through search excerpts; [full] text read; [excerpt] search result text only.

- Epic, Behavior Tree in Unreal Engine, overview: event-driven to "avoid doing unnecessary work every frame"; decorators observe values and abort. <https://dev.epicgames.com/documentation/en-us/unreal-engine/behavior-tree-in-unreal-engine---overview> [excerpt; the page renders by script]
- Epic, BT node reference, decorators: observer aborts, notify on result or value change. <https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-behavior-tree-node-reference-decorators> [excerpt]
- Epic, Tickless StateTree changes (UE 5.6): scheduled tick, sleep, wake on events and delays. <https://dev.epicgames.com/community/learning/tutorials/z3km/unreal-engine-tickless-statetree-changes> [excerpt]; API `FStateTreeScheduledTick` (`MakeSleep`, `MakeEveryFrames`, `MakeCustomTickRate`) <https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/StateTreeModule/FStateTreeScheduledTick> [docs]; Tom Looman, UE 5.6 performance highlights <https://tomlooman.com/unreal-engine-5-6-performance-highlights/> [excerpt]
- Epic, MassLOD API: LOD collector, `TMassLODTickRateController`, `FMassSimulationVariableTickParameters` (`TickRates`, `bSpreadFirstSimulationUpdate`). <https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/MassLOD> [docs]; Mass StateTree ticks only when signalled (Epic forum answer) <https://forums.unrealengine.com/t/statetree-task-only-ticking-once/747998> [excerpt]
- Jack, "Tactical Position Selection", Game AI Pro ch. 26 (2013), 26.7.5 asynchronous evaluation and time-slicing (Crysis 2). <http://www.gameaipro.com/GameAIPro/GameAIPro_Chapter26_Tactical_Position_Selection.pdf> [excerpt]
- Zubek, "1000 NPCs at 60 FPS", Game AI Pro 3 ch. 34 (2017). <https://www.gameaipro.com/GameAIPro3/GameAIPro3_Chapter34_1000_NPCs_at_60_FPS.pdf> [excerpt]
- Sunshine-Hill, "Phenomenal AI Level-of-Detail Control with the LOD Trader", Game AI Pro (2013), listed on <https://www.gameaipro.com/> [title only; the chapter PDF was not reached]
- Ocio Barriales, "You had me at 'AAAAHHH': on the importance of reactions in game AI", Game AI Pro Online Edition 2021 ch. 11: reactions as BT priority with aborts, injected behaviours, or a separate rule system. <https://www.gameaipro.com/GameAIProOnlineEdition2021/GameAIProOnlineEdition2021_Chapter11_You_had_me_at_AAAAHHH_On_the_importance_of_reactions_in_game_AI.pdf> [full, sections 1 to 6]
- Not checked this pass: Unity Behavior and DOTS tick, Decima / Horizon and Killzone AI talks, the UE AI tick group.

**Licence and patents.** All techniques here (event-driven BTs, scheduled ticks, rate tiers, phase spreading, budgets) are described in public docs and talks; no patent was seen in the sources read, and no patent search was run. Register row added: AI tick scheduling, section D of the [legal register](../../plan/legal-register.md). BT naming follows the existing register row (avoid UE "Behavior Tree" naming). No UE source was read.

## 11. Open questions for the owner

1. **Reflexes for same-step reactions.**
   *What*: should urgent reactions (hit flinch, parry trigger, brake) be reactors on the brain's components in the event reactor stage, instead of a second brain tick in the same step?
   *Recommendation*: yes, keep pre-physics as default and post-physics as opt-in, and add reflexes. Also decide whether `NetReceive` gets its own barrier so remote player actions reach blackboards before the brain tick (section 9, gap 2).
   *Why*: the pose and physics react in the same step whichever slot the brain uses; only sends and action events gain, and a reflex gets that gain without ticking a tree twice.
2. **Scheduled ticks, tiers and a counted budget.**
   *What*: brains sleep until a message, key change or timer; rates follow the client sync tiers; ticks are spread by phase; the per-step budget counts node visits, not milliseconds, and no brain waits more than about 4 steps.
   *Recommendation*: yes.
   *Why*: sleeping removes most work at no quality cost, and a counted budget keeps replays and the debugger reproducible while still bounding the step.
3. **Brains only where the authority is.**
   *What*: brains run on the server (or the single-player process); clients get action events and intents; client-only ambient actors may run local brains.
   *Recommendation*: yes; cosmetic client-side choices later, as a presentation feature.
   *Why*: one code path for server, listen server and single-player; agent sync already hides AI latency with scheduled actions.
4. **Latent tasks, results by message.**
   *What*: a BT task that waits (path, perception, animation) keeps a ticket, returns Running and sleeps; the result arrives as a message and wakes the brain. No fiber waits inside the tick.
   *Recommendation*: yes, with per-actor RNG streams and no wall-clock reads in BT nodes.
   *Why*: it never holds the step barrier, never writes another actor's private state, and uses the same path as physics events.
5. **A `BrainSceneSystem` inside the existing tick stages.**
   *What*: a scheduler scene system picks the due brains each step and runs them inside `ActorTickPrePhysics` (and `ActorTickPostPhysics` for opt-ins), batched by BT asset; perception gets its own stage after the spatial update; path work runs off the critical lane.
   *Recommendation*: yes, in the step graph.
   *Why*: no new edge in the step chain, brains stay on the simulation clock, and scheduling has one home.
