# Reactors: A Guide for Game Code (W02.18)

**Status**: guide, written 2026-11-29 for readers who were not part of the design. It follows the [reactor design](../../topics/actors-and-scene/reactor-design.md) (approved by the owner for now, rulings 1 to 36). Only the core is built (registration, build pass, sends, barrier; see [Status at the engine](#status-at-the-engine)); nothing runs reactors or ticks yet, so the samples describe the target. Where this page and the rulings in [actor system](../../topics/actors-and-scene/actor-system.md) 4.5 disagree, the rulings win.

**Reading the samples.** The code is C++23 in the engine's style: `ref<T>` is `T&`, `ref<const T>` is `const T&`, parameters end in an underscore. Some spellings are fixed by a ruling, others are not designed yet and are made up here to give the sample a body.

| Fixed by a ruling | Illustrative, the design leaves it open |
|---|---|
| `target.send(&T::method, args)`, `target.send(T::Message { ... })`, `target.accumulate(&T::field, value)`, `accumulate<Max>`, `<Min>`, `<MaxBy<&R::key>>` | the base that marks a component shared (`SharedComponent`) |
| `struct M : Message<T>`, `Inbox<M>`, `Each<T>` | how a step learns its own `Target` (`self_`) and the elapsed time (`dt_`) |
| `registerReactor(&fn)` with `.require<Tag>()`, `.exclude<Tag>()`, `.before(&other)`, `.maxDt()`, `.emits<M>()`, `.wakeOn<T>()` | `.feedback()`, and `.emits` for an applied method or an accumulated field |
| `Target`, `target.asActor()`, `target.answers(...)`, `ActorView` (working name), `view.get<T>()` | how a step sets a runtime flag (`Flag<Dead>`), walks or rewrites an inbox, asks for a destroy |
| | how a tick is declared, the spatial query call, the clock call, `registry` |

A line that uses an illustrative spelling carries the comment `// illustrative` the first time it shows up in a sample.

### Status at the engine

Checked against engine commit `f4ed2f8db` on `master`, 2026-12-05; the [reactors system page](index.md) has the API as built and working test code.

| In this guide | At `f4ed2f8db` |
|---|---|
| `target.send(&T::method, args)`, `target.send(T::Message { ... })`, `target.accumulate(&T::field, value)`, `accumulate<Max>`, `<Min>`, `<MaxBy<&R::key>>` | built (`Target`, `Send.hpp`); every method, message and field must first be registered in a `MessageTable` (`registerApplied`, `registerConsumed`, `registerAccumulator`), otherwise the send is dropped and counted |
| `struct M : Message<T>`, `Inbox<M>` | built; `Each<T>` is declared only |
| `registerReactor(&fn)` with `.require`, `.exclude`, `.before`, `.maxDt`, `.emits<M>()`, `.wakeOn<T>()` | built on `ReactorRegistry` (constructed over a `MessageTable`; there is no global `registry`), checked by `buildReactorTables` |
| `.feedback()`, `.emits(&T::method)` and `.emits(&T::field)` (marked illustrative in 5.3 and 5.5) | built with these spellings; `.mount(ReactorStage)` also exists |
| the optional sort key of section 3 | `SendScope::setKey(u64)` sets it for the sends that follow |
| `target.answers(...)` | built as `target.answers(&C::method, registry)` |
| `SharedComponent`, `ActorView`, `target.asActor()`, `Flag<T>`, `self_` and `dt_` parameters, `destroy()` from a step, the micro-cycle runner and its cap, the ordering asset in the editor | not built (the ordering pairs exist as `ReactorRegistry::order`) |

One refinement from the code: the doc comments on `Min` and `Max` warn that for floats NaN and -0/+0 make the result depend on the shard split, so section 3's "floats under `Max` and `Min` ... do not round" holds only for floats without NaN and signed zeros.

## 1. The model in one page

Ticks of all actors run in parallel, on any worker, in no promised order. That only works if no tick writes what another tick reads. So the engine splits state into three kinds:

| Kind | Who writes it | Who reads it |
|---|---|---|
| Private component | the owner's tick, and a reactor step on the owner | the owner, and a reactor step on the owner |
| Shared component | reactor steps, in the reactor stage that ends each stage; a later reactor sees what an earlier one wrote | everyone, as const |
| Simulated state (transform, bounds, velocity) | the engine, between stages | everyone |

A **shared** component is what the actor shows: its fields are what others may read, its messages and non-const methods are what others may ask for. A private component may declare messages and methods for others too (a squad member's `Orders`, which the planner sends to and nobody else reads); only its fields stay hidden, and it cannot be watched with `.wakeOn`. The actor's contract is the shared fields plus every message and method. A **reactor** is a plain function the game registers; the engine calls it once per actor (the *subject*) that has something to do, after the ticks of the stage are done. Nothing else writes shared state, so a tick can read it without a lock and without a copy.

A frame has three user-code stages: the pre-physics tick, the physics events, the post-physics tick. Each one ends with a reactor stage. What a stage sends is applied at its end, and the next stage sees the result.

**Words used on this page.**

| Word | Meaning |
|---|---|
| Stage | one of the three user-code phases of a frame, with the reactor stage that ends it |
| Step | one call of one reactor on one actor, its *subject*. The "step rate" and "node step" of section 6 mean simulation frames, not this |
| Micro-cycle | one round inside a reactor stage: records are applied, then the steps run; what the steps send is the input of the next round |
| Touched | a shared component is touched when a record was applied to it or a step took it as `ref<T>`. Written, not necessarily changed |
| Simulated state | what the engine computes between the stages: transforms, bounds and velocities from physics, animation and attachment |
| `Target` | the name of an actor. A plain value that is safe to store in a component; it is not a pointer and may outlive the actor |
| `ActorView` | what a tick gets when it looks at another actor: read-only, see section 2 |
| Shape | the set of component types an actor has |
| Instance | one of many objects that live in a collection and have no actor of their own (a tree of a forest). A `Target` can name one; the first message that needs an actor turns it into one (*promotion*) |
| Space | a streaming cell of the world |
| Node | one server process. A single-player game is one node |

## 2. What a tick may do

| A tick may | How |
|---|---|
| Write its own private components | directly; it sees its own writes at once |
| Read its own shared components | as const |
| Read another actor | `target.asActor()` gives an `ActorView`: handle, shape, `has<T>()`, parent and children, transform and bounds and velocity as of the stage start, shared components as const |
| Affect another actor, or its own shared state | one of the three sends of section 3 |
| Create an actor, or add a component to its own actor | at once; the creating tick may fill it and send to it, everyone else sees it after the stage |
| Destroy | requested at once, executed after the stage |
| Query the space around it | the answer is the state of the stage start, the same for every tick of that stage |

A tick may not write another actor, read another actor's private components (a compile error), keep a pointer to another actor or component, or expect to run before or after some other tick. An actor that moves itself in its tick is seen by the others at its stage-start transform.

The escape: mark the tick **exclusive**. It then runs alone, after the parallel ticks of its stage, and may read and write everything. It costs scale, not correctness. Use it when nothing below fits, and say so in a comment. The mark is fixed per tick function; how it is spelled is not designed yet.

Reading another actor's shared value is always allowed and always shows the value of the stage start. That is good enough to pick a target, to draw a health bar or to decide what to try. It is not good enough to spend the value: by the end of the stage others may have changed it (section 5.3).

## 3. The three send forms

All three write a record into a buffer of the calling worker. Nothing is changed until the reactor stage.

| Form | Call | Order of application | Use it when |
|---|---|---|---|
| Applied method | `target.send(&Vitals::heal, 5)` | sorted | the effect needs only the target's own component, and no one has to veto or rewrite it |
| Consumed message | `target.send(Vitals::Damage { ... })` | sorted | a reactor has to look at the records: rewrite them, compare them, answer them, see other components |
| Accumulator | `target.accumulate(&Vitals::health, -12)` | not sorted | the effects commute: a sum, a minimum, a maximum, "the latest by key" |

Sorted means: by an optional key the sender supplies (input time, priority; how it is passed to `send` is not designed yet), then by sender, then by the sender's own counter. The result is the same for any worker count. Two sends from one sender with the same key arrive in the order they were made.

Rules that follow from the forms:

- A method is applied or consumed, never both. Changing one into the other changes semantics, so the call sites differ on purpose.
- An applied method sees only its own component and does not send. If it has to react further, write a small reactor that watches the component (section 5.1).
- An accumulator has no logic and one operation per field. **Use integers or fixed point for accumulated values.** A float sum depends on the combining order in its last bits, and the combining order depends on the worker count. Floats inside a sorted form are fine, since their order is fixed, and so are floats under `Max` and `Min`, which do not round.
- A record for an actor whose destroy was requested in the same stage still lands: destroys are executed after the micro-cycles. After that, records for it are dropped and counted.
- A send does not check that the target can answer. A message nobody answers is dropped and counted. `target.answers(...)` is the explicit question; its answer may be one stage old.

## 4. When to write a reactor

Write a reactor when one of these holds; otherwise an applied method or an accumulator is enough.

1. The effect needs more than one component of the target (damage against shield, then armour, then health).
2. Records have to be seen together or rewritten (the shield absorbs the first 20 points of this stage).
3. The target has to answer (granted or refused).
4. Something has to happen because a shared value changed (death, a clamp, a derived stat).
5. Shared state changes over time (bleeding, a buff that expires).

A reactor is a function. Its parameters are its declaration: `ref<T>` is a write, `ref<const T>` a read, `ref<Inbox<M>>` an inbox it may rewrite, `ref<const Inbox<M>>` an inbox it reads. A component type the actor has several times (four wheels) arrives as `Each<T>`, a range. It runs on every actor whose shape has all the named components, and on its own actor it may write private components too.

The engine steps a subject for one of three reasons: records arrived for an inbox the reactor takes, timed work is due (`.maxDt`), or a watched component was touched (`.wakeOn<T>()`). A const parameter alone never wakes it: a reactor with only `ref<const T>` parameters and no `.wakeOn` or `.maxDt` never runs. `.require<Tag>()` narrows a reactor to the actors that carry a tag or a runtime flag (5.1) at that moment; `.exclude<Tag>()` leaves those out. A record for an actor the reactor leaves out is dropped: `registerReactor(&takeDamage).exclude<Dead>()` means hits on the dead are ignored from the micro-cycle after the death.

**Testing.** A reactor is a plain function. A test builds the components, builds an `Inbox<M>` from a local array of messages (an inbox is only a view over a sorted range) and calls the reactor. That checks the logic of one step. A step that sends, or that takes `self_`, `dt_` or a flag, needs more than that; how a test supplies those is not designed yet. The order between reactors and the micro-cycles need a running reactor stage; a harness for that is not designed yet.

**Events from physics and animation.** A reactor never sees a contact or an animation notify by itself. The handler that receives the event (a physics event handler, a notify handler in the post-physics tick) sends a message with what the reactor needs: the other `Target`, the contact point, the impulse, the notify's name. A hit by a sword is a contact handler that sends `Vitals::Damage`. This forwarding is game code for now; the engine is expected to take it over later.

**Order.** A reactor that writes a component runs before the reactors that read it; that is derived. An inbox counts like a component: the reactor that rewrites `Inbox<M>` runs before the ones that read it. Two reactors that write the same thing need an order from you: `.before(&other)` at the registration, or an entry in the project's ordering asset, one editor-maintained list of such pairs for reactors that do not know each other. A missing order stops the engine at registration; there is no implicit order.

**Micro-cycles.** A send made inside a step is applied in the next round of the same reactor stage, a *micro-cycle*. A stage runs up to a cap of micro-cycles (a project setting, first default 8). At the cap nothing is dropped: the remaining records carry over to the next reactor stage and a development build reports an error. A reactor states what it sends (`.emits<M>()`); development builds check each send in a step against that list. The flow between reactors must have no cycle, unless one emit in the cycle is marked as feedback (section 5.5).

## 5. Worked examples

The examples share these components. Health is an integer on purpose. Types the samples use without showing them (`Shield`, `Bag`, `ItemId`, `BuffId`, `Stat`, `BuffOp`, `BaseStats`, `Stats`, `buffDef()`) are ordinary game types; `self`, `now`, `damage` and `fireball` are locals of the calling tick; `Vector` is the engine's.

```cpp
struct LastHit {
	u64 time;
	Target source;
	i32 amount;
};

struct Vitals :
	public SharedComponent { // illustrative
public:
	struct Damage :
		public Message<Vitals> {
		Target source;
		u64 time;
		i32 amount;
	};

public:
	i32 health;
	i32 maxHealth;
	LastHit lastHit;

public:
	void heal(const i32 amount_) { health = std::min(health + amount_, maxHealth); }
};

struct Life :
	public SharedComponent {
public:
	struct Died :
		public Message<Life> {
		Target killer;
	};
};

struct Dead {}; // a runtime flag, not a component
```

### 5.1 Death check with `wakeOn` and a runtime flag

Damage is a consumed message, so a shield can rewrite it before health sees it.

```cpp
void applyShield(ref<Inbox<Vitals::Damage>> hits_, ref<Shield> shield_) {
	for (auto& hit : hits_) { // illustrative: walking and rewriting an inbox
		const auto absorbed = std::min(hit.amount, shield_.points);
		shield_.points -= absorbed;
		hit.amount -= absorbed;
	}
}

void takeDamage(ref<const Inbox<Vitals::Damage>> hits_, ref<Vitals> vitals_) {
	for (const auto& hit : hits_) {
		if (hit.amount <= 0 or vitals_.health <= 0) {
			continue;
		}

		vitals_.health -= hit.amount;
		vitals_.lastHit = LastHit { .time = hit.time, .source = hit.source, .amount = hit.amount };
	}
}

void checkDeath(ref<const Vitals> vitals_, ref<Flag<Dead>> dead_, const Target self_) { // illustrative: Flag, self_
	if (vitals_.health > 0 or dead_.isSet()) {
		return;
	}

	dead_.set();
	self_.send(Life::Died { .killer = vitals_.lastHit.source });
}

registry.registerReactor(&applyShield); // illustrative: registry
registry.registerReactor(&takeDamage);
registry.registerReactor(&checkDeath)
	.wakeOn<Vitals>()
	.emits<Life::Died>();
```

What happens when a tick calls `target.send(Vitals::Damage { .source = self, .time = now, .amount = 12 })`:

| When | What |
|---|---|
| The tick | the record goes into the worker's buffer |
| Reactor stage, micro-cycle 1 | `applyShield` rewrites the inbox, `takeDamage` reads it and writes `Vitals` (order derived: the inbox writer runs first; an actor without a `Shield` is not a subject of `applyShield`). Writing `Vitals` marks the actor as touched, so `checkDeath` steps it in the same micro-cycle, after the writers. It sets `Dead` and sends `Life::Died`. |
| End of micro-cycle 1 | the flag `Dead` is published |
| Micro-cycle 2 and later | reactors registered with `.require<Dead>()` now work on the actor, the reactor that takes `Inbox<Life::Died>` runs (loot, score for the killer, the death animation request; not shown) |
| Next user-code stage | every tick reads the new `health` through the actor's view |

Points to take from it:

- `checkDeath` is not a sweep over all actors. It steps only actors whose `Vitals` was touched in this micro-cycle: 20,000 alive and 800 of them hit or healed means 800 steps.
- Touched means written, not changed. The values are not compared, so the step checks what it needs itself.
- A watching reactor may write the component it watches: a clamp is `void clampHealth(ref<Vitals> vitals_)` with `.wakeOn<Vitals>()`. It runs once per touched actor and does not wake itself. It writes `Vitals` like `takeDamage`, so their order is stated: `registerReactor(&takeDamage).before(&clampHealth)`. `checkDeath` reads `Vitals`, so it is ordered after the clamp and sees the clamped value in the same micro-cycle. A reactor that ran before a writer is not called again for that write; if it has to react, the writer sends it a message.
- Inside micro-cycle 1 a later reactor does not see `Dead` through the flag. It can read `Vitals`, which the earlier reactor wrote.
- A runtime flag is shared state: a reactor step sets it directly on its subject, as `checkDeath` does. A tick cannot; it sends an applied method or a message, and the flag changes when that is applied (the spelling is not designed yet). Prefer a flag over adding or removing a component; that stays possible but costs scale.
- `heal` is an applied method: it changes its own component and nothing else, so it cannot set a flag, send or look at a shield. It marks `Vitals` as touched as well, so `checkDeath` runs after a heal too and returns at once.

### 5.2 An accumulator with a last-hit record

A swarm of 500 archers hits one boss. Nothing vetoes or rewrites the hits, so they do not have to be sorted:

```cpp
// in the archer's tick; now is the node's step time
target.accumulate(&Vitals::health, -damage);
target.accumulate<MaxBy<&LastHit::time>>(&Vitals::lastHit, LastHit { .time = now, .source = self, .amount = damage });
```

The engine combines the 500 records per worker before anything is bucketed: at most one sum and one `LastHit` per worker reach the boss. The sum is folded into `health`, the record with the largest `time` is kept in `lastHit`, the boss is marked as touched, and the same `checkDeath` of 5.1 runs. Two records with the same `time` are compared by sender and counter, so the winner is the same on every run; that is a comparison inside the fold, the records are still not sorted.

What this form cannot do:

- No shield, no armour that wears per hit, no "heal only if not poisoned". As soon as the sequence or a condition per record matters, use the consumed message of 5.1.
- The sum has lost its sources. `MaxBy` and `MinBy` keep one whole record, not the list. "The hit before the last" is a sorted inbox.
- Keys from senders on different server nodes compare only as well as the clocks of those nodes agree (section 6).
- The key comes from the sender. Without a meaningful key (`time = 0` everywhere), "last" is a fixed but arbitrary winner.
- One operation per field. `Vitals::health` is a sum here; registering a second operation on it stops the engine at registration.
- Nothing clamps. A heal sent as `accumulate(&Vitals::health, 5)` can exceed `maxHealth`, which is why 5.1 heals through the applied method; a clamp is a reactor with `.wakeOn<Vitals>()`.

Mixing both forms on one actor works: the accumulated values are folded when the inbox is applied, before the steps run.

### 5.3 Request and grant: spend mana that others can drain

A caster has 50 mana and wants to spend 40. In the same stage two enemies drain 15 each. A tick that reads `mana.amount`, sees 50 and casts has spent mana that is gone by the end of the stage. Do not check and then spend: **ask, and act on the grant.**

```cpp
struct Mana :
	public SharedComponent {
public:
	struct Spend :
		public Message<Mana> {
		u32 spell;
		i32 cost;
	};

	struct Drain :
		public Message<Mana> {
		Target to;
		i32 amount;
	};

public:
	i32 amount;

public:
	void add(const i32 amount_) { amount += amount_; }
};

struct Casting { // private: only the caster's tick and steps on the caster see it
	u32 granted;
};

void drainMana(ref<const Inbox<Mana::Drain>> drains_, ref<Mana> mana_) {
	for (const auto& drain : drains_) {
		const auto taken = std::min(drain.amount, mana_.amount);
		mana_.amount -= taken;
		drain.to.send(&Mana::add, taken);
	}
}

void grantMana(ref<const Inbox<Mana::Spend>> requests_, ref<Mana> mana_, ref<Casting> casting_) {
	for (const auto& request : requests_) {
		if (request.cost > mana_.amount) {
			continue;
		}

		mana_.amount -= request.cost;
		casting_.granted = request.spell;
	}
}

registry.registerReactor(&drainMana)
	.before(&grantMana)
	.emits(&Mana::add); // illustrative: stating an applied method as an emit
registry.registerReactor(&grantMana);
```

The caster's pre-physics tick sends `self.send(Mana::Spend { .spell = fireball, .cost = 40 })` and does nothing else. In the reactor stage the drains are applied first, because the game said so with `.before`: both reactors write `Mana`, and without a stated order the engine stops at registration. 20 mana are left, the request is refused. The caster's tick of a later stage reads its private `Casting::granted` and casts only if the spell is there (and clears the field; it owns it).

- The mana is spent when the request is granted, not when it is sent. A refusal is the missing grant: the tick of the next stage finds `granted` unchanged. A game that wants a reason writes it into `Casting` the same way.

- The grant is written straight into the caster's private state, because a step may write everything on its own subject. No answer message is needed when the one who asks is the subject itself.
- Requests are granted in inbox order. The sample keeps one grant (`granted`, with 0 as "none"); a caster that may ask for several spells in one stage keeps a list.
- The cost: the answer exists one stage later. A request in the pre-physics tick is answered before the physics event stage of the same frame.
- The same shape solves every "take a shared thing" case: a cover spot, a seat, a pickup. The thing grants one claim and refuses the rest. Do not read what the peers chose and pick something else: two agents then swap choices every step.

### 5.4 A link list: leech

A leech moves mana from several victims to one caster for some seconds. There is no actor per link. One endpoint, here the caster, keeps the list, and its timed step walks it and sends.

```cpp
struct LeechLink {
	Target victim;
	i32 perSecond;
	f32 remaining; // seconds left, see section 6
	f32 carry;     // fraction of a point not yet sent
};

struct Leech { // private
	Vector<LeechLink> links;
};

void runLeech(ref<Leech> leech_, const Target self_, const f32 dt_) { // illustrative: self_, dt_
	for (auto& link : leech_.links) {
		const auto exact = static_cast<f32>(link.perSecond) * std::min(dt_, link.remaining) + link.carry;
		const auto amount = static_cast<i32>(exact);

		link.carry = exact - static_cast<f32>(amount);
		link.remaining -= dt_;

		if (amount > 0) {
			link.victim.send(Mana::Drain { .to = self_, .amount = amount });
		}
	}

	std::erase_if(leech_.links, [](ref<const LeechLink> link_) { return link_.remaining <= 0.F; });
}

registry.registerReactor(&runLeech)
	.maxDt(0.5F)
	.emits<Mana::Drain>();
```

`drainMana` of 5.3 answers with what it could really take, so the caster never gains mana the victim did not have. That answer is request and grant again: an amount that depends on the target comes back one micro-cycle later. A flat effect (a regeneration aura of 2 points per second) needs no answer and uses `accumulate`.

- `.maxDt(0.5F)` says the leech tolerates steps of up to half a second. Near the player it runs every step; far away or under load the engine calls it less often with a larger `dt_`. Multiply by `dt_`, never count calls. The `carry` keeps small rates from rounding to nothing at a short `dt_`; it is a float in a single writer's private state, which is fine.
- **Not atomic.** The victim loses the mana in one micro-cycle, the caster gains it in the next. If the caster is destroyed in between, the amount is gone (dropped and counted). It can be lost, it cannot be doubled. Order such transfers "take first, then give".
- **Stale entries.** A victim that no longer exists gets records that are dropped and counted until the entry is removed; here the duration removes it. A victim that must know its leeches keeps a reverse list, filled by sends.
- **One stage late for instances.** If the victim is an instance without identity (one mana crystal out of a field of 10,000), the first message promotes it to an actor and arrives one stage later than it would at an actor. This is a known limit of the design.
- A hub with thousands of links is one worker by nature. Split it by game design (per region, per group).
- A tether that pulls is not a send. It is a constraint or an impulse into the physics input.

### 5.5 Escrow trade

Two players trade 100 gold for a sword. Two independent sends ("remove gold here, add gold there") can half-fail. So the trade is a subject of its own: a small escrow actor that both sides only ever send to. It reserves on both sides, then commits or releases.

```cpp
struct Wallet :
	public SharedComponent {
public:
	struct Reserve :
		public Message<Wallet> {
		Target escrow;
		i64 amount;
	};

public:
	i64 gold;
	i64 held; // reserved for escrows, not spendable

public:
	void commit(const i64 amount_) { held -= amount_; }

	void release(const i64 amount_) {
		held -= amount_;
		gold += amount_;
	}

	void deposit(const i64 amount_) { gold += amount_; }
};

struct Trade :
	public SharedComponent {
public:
	struct Begin :
		public Message<Trade> {
		Target buyer;
		Target seller;
		i64 price;
		ItemId item;
	};

	struct Reserved :
		public Message<Trade> {
		Target from;
		bool ok;
	};

public:
	Begin terms;
	u8 waiting;
	bool buyerOk;
	bool sellerOk;
	f32 remaining; // seconds until the trade gives up, see section 6
};

void holdGold(ref<const Inbox<Wallet::Reserve>> requests_, ref<Wallet> wallet_, const Target self_) {
	for (const auto& request : requests_) {
		const auto ok = request.amount <= wallet_.gold;
		if (ok) {
			wallet_.gold -= request.amount;
			wallet_.held += request.amount;
		}

		request.escrow.send(Trade::Reserved { .from = self_, .ok = ok });
	}
}

void runTrade(
	ref<const Inbox<Trade::Begin>> begin_,
	ref<const Inbox<Trade::Reserved>> answers_,
	ref<Trade> trade_,
	const Target self_
) {
	for (const auto& begin : begin_) {
		trade_.terms = begin;
		trade_.waiting = 2;
		begin.buyer.send(Wallet::Reserve { .escrow = self_, .amount = begin.price });
		begin.seller.send(Bag::Reserve { .escrow = self_, .item = begin.item });
	}

	for (const auto& answer : answers_) {
		(answer.from == trade_.terms.buyer ? trade_.buyerOk : trade_.sellerOk) = answer.ok;
		--trade_.waiting;
	}

	if (answers_.empty() or trade_.waiting != 0) {
		return;
	}

	/**/

	ref<const Trade::Begin> terms = trade_.terms;
	if (trade_.buyerOk and trade_.sellerOk) {
		terms.buyer.send(&Wallet::commit, terms.price);
		terms.seller.send(&Bag::commit, terms.item);
		terms.seller.send(&Wallet::deposit, terms.price);
		terms.buyer.send(&Bag::deposit, terms.item);

	} else {
		if (trade_.buyerOk) { terms.buyer.send(&Wallet::release, terms.price); }
		if (trade_.sellerOk) { terms.seller.send(&Bag::release, terms.item); }
	}

	self_.destroy(); // illustrative: runs after the micro-cycles of this stage
}

registry.registerReactor(&holdGold)
	.emits<Trade::Reserved>().feedback(); // illustrative spelling
registry.registerReactor(&runTrade)
	.emits<Wallet::Reserve>()
	.emits<Bag::Reserve>(); // plus the applied methods it sends
```

`Bag` and `holdItem` mirror `Wallet` and `holdGold` and are left out; `Reserved::from` tells the escrow which side answered. The tick that starts the trade creates the escrow actor and sends `Trade::Begin` to it in the same tick; a created actor exists at once for its creator, and the record waits for the reactor stage like any other. One escrow serves one trade: it gets `Begin` once, and it is destroyed when the trade is settled, whether it went through or not. The starter refuses a trade of an actor with itself.

| Micro-cycle | Who steps | What |
|---|---|---|
| 1 | escrow | takes `Begin`, sends the two reserve requests |
| 2 | buyer, seller | each moves the goods to `held` if it has them, answers `Reserved` |
| 3 | escrow | both answers in: sends commit and deposit, or release; asks for its destroy |
| 4 | buyer, seller | the applied methods run; nothing steps |

- **The feedback mark.** `runTrade` emits a message that `holdGold` consumes, and `holdGold` emits one that `runTrade` consumes. That is a cycle in the message flow, and a cycle stops the engine at registration unless one emit in it is marked as feedback. `.feedback()` marks the emit it follows, here the answer. One marked emit per cycle is enough. The mark says: I know this loops, and it ends. It ends here because the trade only moves forward. Marked cycles are the only place the micro-cycle cap can be hit, so keep the default cap above the hops your longest exchange needs.
- **Answers may come late.** A side that is an instance answers one stage later (5.4), a side on another server node at least one step later, and at the cap the rest carries over. So the escrow keeps its progress in its component (`waiting`, `buyerOk`, `sellerOk`) and never assumes "both answers in one step".
- **Answers may never come.** If a side was destroyed, its request is dropped. The escrow therefore has a `remaining` duration and a second, timed reactor (`.maxDt`) that releases what was reserved and destroys the escrow when it runs out. It is left out here; it has the shape of 5.4.
- **Not atomic.** Between micro-cycles 3 and 4 nothing is observable on one node. Across nodes, commit and deposit land in different steps: for a moment the gold is in neither wallet. It is never in both, because the goods are held before anything is given. A trade that must survive a crash is a database transaction as well; the escrow does not replace it.
- `held` is a sum, so one wallet can serve several escrows at once. Requests are answered in inbox order: the first trade that asks gets the gold.
- A market is the same kind of coupling with one long-lived subject: one actor with an order book and a sorted inbox. A party loot pool lives on the party actor.

### 5.6 A buff system

The engine ships no stock effects reactor, on purpose: what a buff may do shapes the game. This is the pattern to build one. The point of it: **the order between modifiers comes from data, not from reactor types.** One small set of reactors serves every buff the designers write.

```cpp
struct BuffDef { // a row of a data asset
	u16 order;   // lower runs first: adds before multipliers, by the designers' choice
	Stat stat;
	BuffOp op;   // eAdd, eMultiply
	i32 value;   // points for eAdd, permille for eMultiply
	f32 duration;
};

struct Modifier {
	BuffId id;
	Target source;
	f32 remaining;
};

struct Buffs :
	public SharedComponent {
public:
	struct Apply :
		public Message<Buffs> {
		BuffId id;
		Target source;
	};

public:
	Vector<Modifier> active; // kept sorted by BuffDef::order, then by arrival
};

// orderOf: a projection from a Modifier to its BuffDef::order
void receiveBuffs(ref<const Inbox<Buffs::Apply>> applied_, ref<Buffs> buffs_) {
	for (const auto& apply : applied_) {
		ref<const BuffDef> def = buffDef(apply.id);
		const auto where = std::ranges::upper_bound(buffs_.active, def.order, {}, orderOf);
		buffs_.active.insert(where, Modifier { .id = apply.id, .source = apply.source, .remaining = def.duration });
	}
}

void expireBuffs(ref<Buffs> buffs_, const f32 dt_) {
	for (auto& modifier : buffs_.active) {
		modifier.remaining -= dt_;
	}

	std::erase_if(buffs_.active, [](ref<const Modifier> modifier_) { return modifier_.remaining <= 0.F; });
}

void foldBuffs(ref<const Buffs> buffs_, ref<const BaseStats> base_, ref<Stats> stats_) {
	stats_.values = base_.values;
	for (const auto& modifier : buffs_.active) {
		ref<const BuffDef> def = buffDef(modifier.id);
		auto& value = stats_.values[std::to_underlying(def.stat)];
		value = def.op == BuffOp::eAdd ? value + def.value : value * def.value / 1000;
	}
}

registry.registerReactor(&receiveBuffs)
	.before(&expireBuffs);
registry.registerReactor(&expireBuffs)
	.maxDt(0.5F);
registry.registerReactor(&foldBuffs)
	.wakeOn<Buffs>();
```

- `receiveBuffs` and `expireBuffs` both write `Buffs`, so their order is stated. `foldBuffs` reads `Buffs` and is ordered after both by derivation. It writes `Stats`, which the ticks of the next stage read as const.
- The engine does not sort the list. `receiveBuffs` inserts each modifier at its place by the data's `order`, the other two reactors keep the sequence, and the inbox is sorted, so two buffs of equal `order` applied in one stage land in the same sequence on every run. Stats are integers and permille, so the fold gives the same result on every machine.
- `foldBuffs` is woken by `Buffs` only. If base stats change at runtime, `BaseStats` is a shared component and the registration adds `.wakeOn<BaseStats>()`.
- `foldBuffs` wakes whenever `Buffs` was written, which includes every `expireBuffs` step in which nothing ran out (touched is not changed). If a measurement shows that this matters, let `expireBuffs` step only actors that carry a runtime flag such as `Buffed` (`.require<Buffed>()`).
- A buff from a slowed zone lasts its simulated time, not wall time: see section 6.
- What it leaves out, and what a real system has to design: stacking rules, dispel, a buff that reacts to a hit (that is a reactor taking `Inbox<Vitals::Damage>` and `ref<const Buffs>`, ordered before `takeDamage`), and what a buff's source may learn about it.

## 6. Timed state: a remaining duration or the node clock, never a world clock

Under load the engine degrades in steps. A space over budget runs its timed reactors less often, with a larger `dt_`, up to the reactor's `maxDt`. A server node over budget lowers its step rate, also with a larger `dt_`. As the last step, and only if the project enables it, a node dilates time: it runs fewer steps per second with the same `dt_`, so its simulated time falls behind the wall clock. Under load, records are never shed.

So there is no world-wide "now" that game state may depend on.

| Do | Do not |
|---|---|
| `modifier.remaining -= dt_;` and expire at `<= 0` | `expiresAt = worldClock() + 10` |
| read the clock of the own node, for keys and stamps (`LastHit::time`) | compare a stamp against another node's clock |
| scale an effect by `dt_` | count steps or calls |
| declare the largest `dt_` a reactor tolerates with `.maxDt` | assume the step rate of the development machine |

A remaining duration lasts its simulated time everywhere, survives a move of the actor to another node, and needs no clock at all. A stamp from the node clock is good for ordering events inside one node; two nodes at different time scales do not agree on it. An expiry time taken from the node clock is correct only while the actor stays on that node, so take the remaining duration unless something forces a point in time.

## 7. Limits to know

| Limit | Where it bites | What to do |
|---|---|---|
| A send is applied at the end of the stage, a reply one micro-cycle later | request and grant, drains | act on the grant in a later stage; do not poll in the same tick |
| A message to an instance without identity arrives one stage later than at an actor | fields of pickups, crystals, procedural objects | do not assume the same-stage answer; keep progress in state |
| Micro-cycle cap (default 8) with carry-over to the next reactor stage | marked feedback cycles only | keep exchanges short; the development build reports the chain that hit the cap |
| A transfer by sends is not atomic | leech, trade | take first, then give; durable trades also go through the database |
| A message nobody answers is dropped and counted | stale links, destroyed targets | `target.answers(...)`, durations, reverse lists |
| An accumulated value has no sources and no order | "who gets the kill" | `MaxBy`, or a sorted form |
| A float sum is not exact across worker counts | accumulators | integers or fixed point |
| Queries and `ActorView` show the stage start | an actor that moved itself this tick | follow simulated things in the post-physics tick; attach to things that move by script |
| A record that crosses a server node costs at least one step | everything between nodes | the same code; never assume same-step answers from far away |

## 8. Where to read on

- [Reactor design](../../topics/actors-and-scene/reactor-design.md): the full model, the barrier order, the task graph rows.
- [Actor system](../../topics/actors-and-scene/actor-system.md) 4.5: the rulings, the table "Patterns for game code" and the owner's use cases.
- [Reactor exploration notes](../../sources/reactor-exploration-notes.md): related work and the rejected alternatives.
