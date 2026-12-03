# Research: Concurrency, Fibers and Task Graph

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/concurrency-fibers.md) and [work packages](../work/concurrency-fibers.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves the still-open chunks: **W02.0** (measure primitives: switch cost, stack, TLS), **W02.7** (coroutine bridge, Q02.5/Q02.6), **W02.16** (lane-policy hot spots, lock-free FIFO candidate), **W02.9** (frame pacing, only touched by the engine-loop talks), **W02.19** (worker priority, OS side only), and the standing verification practice (`verifying-concurrency` skill: TLA+, Relacy, stress).

Skipped as closed or designed elsewhere: W02.1-W02.5, W02.8, W02.10, W02.13-W02.15 (waitables, affine thread, task graph, worker policy, lane policy; see [fiber scheduler](../../architecture/fiber-scheduler-exploration.md), [task graph](../../architecture/task-graph-design.md), [lane policy](../../architecture/lane-policy-exploration.md), [worker policy](../../architecture/worker-policy-design.md)). W02.17/18/20 (actor and ACS data) are not concurrency primitives and are out of scope here. EEVDF (kernel docs, verified) is already in [research-runtime](../sources/research-runtime.md#1-fiber-and-job-schedulers) and is not repeated.

Existing source reports reused: [research-runtime section 1](../sources/research-runtime.md) (Gyrling, Blumofe-Leiserson, Chase-Lev, Le et al. were abstract/listed only there; Le et al. is now read in full below).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Work stealing vs sharing | Per-worker deque correctness taken only from Le et al. (not from memory) | Chase-Lev deque per lane per worker | Replace lane FIFO with deques (trigger: W02.16 profile shows lane-lock cost, after the full fiber set per Q02.2) | Naive seq_cst translation of Chase-Lev |
| Fiber vs coroutine | Fibers for the scheduler (ruling Q02.5); measure W02.0 on clang-cl | Asm switch (Boost.Context style) vs Win32 fiber; coroutine adapter for leaf async | Stackless-only redesign | UMS, ucontext |
| Job-system precedent | Naughty Dog / Bungie counter and job-graph model as shipped reference | Bungie resource-access tracking for task-graph checks | Frostbite FrameGraph talk for pass-level jobs (belongs to render graph) | Console-specific numbers |
| Priority and lanes | Prompt-scheduling theory as vocabulary for the lane policy review | Adaptive priority scheduling idea for wait boost | Provable-bound schedulers | Cilk-style priority-free assumptions |
| Libraries to study | | marl (fibers, Apache-2.0), Taskflow (MIT), Boost.Context (BSL) as read-only references | oneTBB task arenas | Vendoring any of them (in-house per work page) |
| Formal verification | TLA+ models beside sources; Relacy (BSD) for atomics | C11Tester, GenMC as extra checkers | CDSChecker (old, GPL-era licence unclear) | Reliance on TSan on clang-cl |
| Stress testing | Stress loops as a third layer, on weak-memory-sensitive code only | | Randomised-scheduler (PCT-style) harness | |

## Work stealing versus work sharing  (Serves: W02.16, Q02.2, Q02.8)

- Current design is work sharing: one FIFO per lane behind one spin lock; the W02.16 profile shows `SpinLock` compare-and-swap at 203 samples (83 % from `FifoWorkSet::pop`). Owner ruling (Q02.2, W02.16 note): lock-free is not faster than a light lock by itself; decide by measurement after the fiber feature set exists.
- Le et al. give the only rigorous weak-memory treatment of the Chase-Lev deque: a correctness proof of an optimised ARM/POWER implementation, plus x86 and portable C11 variants. Measured on a Core i7-2720QM (4 cores, 2.2 GHz), a 2x12-core Opteron 6164HE (1.7 GHz) and a Tegra 3 (4 cores), GCC 4.7. Optimised variants are at least 1.5x faster than the naive seq_cst translation at low steal rates; the gain drops on the 24-thread Opteron at high contention. Peak relative throughput above 85 % on ARM, above 50 % on x86, because the one full fence in `take` sits on the critical path of x86.
- Limits for us: tasks were empty (Fibonacci style), at most 24 threads, 2012 hardware, depth-first Cilk workload with FIFO-incompatible order. Chase-Lev is LIFO for the owner, FIFO for thieves; it has no priorities and no deadline order, so lanes would mean one deque set per lane per worker plus a scan order, and the ruled lane features (deadline lanes, inheritance, wait boost, time floor, Frame-first allocation) need a priority-aware steal path. No evidence found that this composes cheaply.
- Blumofe-Leiserson (JACM 1999, expected time T1/P + O(T_inf) for fully strict computations) is the bound that justifies stealing; "fully strict" does not hold for fibers that wait on counters, so the bound is guidance only.
- Taskflow (TPDS 2022) is a modern, measured work-stealing runtime over task graphs: up to 29 % faster, 1.5x less memory, 1.9x throughput versus oneTBB on a 40-CPU, 4-GPU ML workload. Different workload class (large static graphs); not transferable to a 16 ms frame.
- marl (Google) is the closest open fiber plus thread-pool design (Apache-2.0, Windows supported, archived Apr 2026): a waiting task yields to other work on the same thread; its README documents the hazards we also have (blocking calls stall a worker, no blocking primitive while holding a `std::mutex`).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Le, Pop, Cohen, Zappa Nardelli, Correct and Efficient Work-Stealing for Weak Memory Models | 2013, PPoPP | full | Should (as the reference if a deque is ever built) | Only proof of a tuned deque on weak memory; copy its orderings, never re-derive |
| Chase, Lev, Dynamic Circular Work-Stealing Deque | 2005, SPAA | listed | Can | Base algorithm; growth and reclamation cost to be checked |
| Blumofe, Leiserson, Scheduling Multithreaded Computations by Work Stealing | 1999, JACM | listed | Revisit | Bound requires strictness; fibers with waits break it |
| Huang et al., Taskflow | 2022, IEEE TPDS | abstract | Can | Reference for graph + stealing runtime; MIT |
| Google marl | repo, archived 2026 | abstract | Can | Fiber scheduler precedent on Windows; study only |
| Naive seq_cst deque (Le et al. `seqcst` variant) | 2013 | full | Ignore | 1.5x slower than tuned at low contention |

## Fibers versus stackless coroutines  (Serves: W02.0, W02.7, Q02.3, Q02.5)

- Switch cost (Boost.Context docs, gcc 6.3, 2x Xeon E5-2620v4 2.2 GHz, Linux): fcontext 9 ns / 19 cycles, Windows Fiber 49 ns / 98 cycles, ucontext 547 ns. Linux numbers; Windows asm-vs-Fiber ratio (about 5x) is the thing to re-measure in W02.0 on clang-cl.
- P1364 (Nishanov, Microsoft, 2018) argues against fibers: memory footprint of stacks, switch cost (its Wandbox benchmark reports about 20x versus compiler coroutines), and the TLS hazard: after an inlined call the optimiser may cache a TLS address across a fiber switch, so a fiber resumed on another thread writes the old thread's variable. Microsoft's own history with fibers and UMS (deprecated advice from 2005) is cited. It is a position paper by a coroutine author; use for the hazard list, not as a verdict. The TLS-caching hazard directly maps to the W02.0 experiment "TLS address caching across `co_await` on clang-cl 22" and to the `thread_local` ban in the topic page.
- Ruling Q02.5 (all coroutines run on fibers) means the TLS risk applies to both facilities, so P1364's strongest point is already inside the design; keep the debug thread-id assert.
- Shipped precedent for fibers (Naughty Dog, PS4 60 fps *The Last of Us Remastered*; Bungie Destiny "job fibers"): see next section. Both are console-fixed hardware with a custom OS, so TLS, tooling and thread-affine API problems were controlled.
- Tracy is the profiler the topic page assumes; fiber annotation support is documented in its manual (not opened here; the repo page did not describe fibers).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Nishanov, P1364R0 Fibers under the magnifying glass | 2018, WG21 | abstract + skim (TLS, case studies sections) | Should (as hazard list) | Concrete TLS-caching failure; argues for stackless, which the ruling does not follow |
| Kowalke, Boost.Context performance | 2014-2024 docs, BSL-1.0 | full | Can | Asm switch is 5x cheaper than Win32 fiber on Linux Xeon; licence allows vendoring the asm if wanted |
| Win32 Fibers / UMS | n/a | listed (research-runtime) | Ignore UMS; Can Win32 fiber as fallback | UMS deprecated; Win32 fiber is the baseline in W02.0 |
| C++ coroutine adapter on waitables | n/a | n/a | Can | Matches topic guidance for leaf async |

## Job-system precedent and frame structure  (Serves: W02.0, W02.9, W02.11 context)

- Gyrling (Naughty Dog, GDC 2015): fiber job system used to hit 60 fps on PS4; page lists fibers, frame-centric design, allocation patterns and lock strategies. Slides and video not opened; details (counter waits, one thread per core) remain as in [research-runtime](../sources/research-runtime.md).
- Genova (Bungie, GDC 2015): nearly the whole Destiny engine as a job graph, "job fibers", and a runtime tracker that checks every read, write, create and destroy happens at a safe point in the frame. This is the closest precedent to Heliogrim's declared read/write sets (Q02.10 closed key set) and a candidate for a debug-only access checker.
- Tatarchuk (Bungie, GDC 2015): multithreaded renderer on a job system, low latency across four consoles; relevant to render-graph v2 recording in jobs. Slide PDF exceeded the fetch limit and was not read.
- O'Donnell (Frostbite, GDC 2017): FrameGraph, render passes and resources as a graph. Abstract does not mention job execution; belongs to the render-graph research page.
- All four are console-era (2015-2017) with 8 fixed cores; non-transferable numbers. Still the only public AAA fiber precedent.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Gyrling, Parallelizing the Naughty Dog Engine Using Fibers | 2015, GDC | abstract | Should | Shipped reference for fibers plus counters |
| Genova, Multithreading the Entire Destiny Engine | 2015, GDC | abstract | Can | Access-safety tracking idea for task graph debug mode |
| Tatarchuk, Destiny's Multithreaded Rendering Architecture | 2015, GDC | abstract | Revisit | Trigger: render graph v2 pass recording design |
| O'Donnell, FrameGraph | 2017, GDC | abstract | Revisit | Belongs to render-graph topic |

## Priority, lanes and wait boost  (Serves: W02.16, W02.19, Q02.8)

- The ruled lane policy (deadline lanes, inheritance, wait boost, time floor, Frame-first with caps) already exceeds what game-engine talks describe; the relevant theory is the "prompt scheduling" line: Singer et al. (SPAA 2020) give Adaptive Priority Scheduling, approximating the principle that a ready higher-priority task is never delayed by a lower one, on a work-stealing runtime; Muller et al. (PLDI 2020) type-check priority inversion for futures in a Cilk-based C++ runtime (artifact on Zenodo). Both are research runtimes; abstracts and titles only were confirmed, not bodies.
- Use: vocabulary and a check that Heliogrim's future-wait inheritance (boost) avoids the inversion class those papers formalise. Not a drop-in.
- OS-priority side (W02.19, #224: 0 of 32,000 frames over 30 ms at High class versus 70 at Normal) is internal measurement; no external source needed. EEVDF remains the reference fairness model (see research-runtime).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Singer et al., Priority Scheduling for Interactive Applications | 2020, SPAA | listed | Can | Prompt-scheduling approximation on work stealing; check against boost rules |
| Muller et al., Responsive Parallelism with Futures and State | 2020, PLDI | listed | Revisit | Priority inversion on futures; trigger: wait-boost redesign |
| Muller et al., Responsive Parallelism with Synchronization | 2023, PLDI | listed | Revisit | Extends to locks; trigger: shared-read exclusive-write mutex design (Q02.2 feature set) |

## Formal verification and stress testing  (Serves: verifying-concurrency practice, W02.16 BatchState model gap)

- Practice already in tree: TLA+ models (`Schedule.tla`, six beside sources). Industry evidence for the method: AWS (Newcombe et al., CACM 2015) used TLA+ on ten large systems and found bugs no other technique found; listed only. TLA+ checks the algorithm, not the C++ memory ordering.
- Relacy (Vyukov): header-only, replaces `std::atomic`, explores interleavings under a C++11 memory-model simulation; finds races, use-after-free, deadlock, livelock. Current licence is 3-clause BSD (dvyukov/relacy); early 2008 releases were non-commercial and one mirror claims BSD plus GPLv3, so vendor only from the upstream repo and re-check the file. Not opened beyond licence file listing in search. Deferred item in W02.16: `BatchState` has no concurrency model and "needs Relacy".
- CDSChecker (Norris, Demsky, OOPSLA 2013; TOPLAS 2016) found errors in a published work-stealing queue and an SPSC queue; C11Tester (Luo, Demsky, ASPLOS 2021, arXiv 2102.07901) covers a larger fragment of the C/C++ model including ARM behaviours and compares against tsan11/tsan11rec. Abstract only.
- GenMC (Kokologiannakis): stateless model checker at LLVM IR level, Apache-2.0 or MIT, LLVM 19-22, GNU/Linux and macOS; Windows only best-effort via MSYS2, MSVC unsupported. Useful as an offline CI job on WSL or Linux, not on the primary toolchain.
- TSan on clang-cl was flagged unverified in [research-runtime](../sources/research-runtime.md); not re-checked. Treat as unavailable until a spike proves otherwise; Relacy and GenMC do not need it.
- Stress loops: no external source needed; they find only bugs the host memory model exposes (x86 is strong, so weak-memory orderings are untested on the dev machine). Le et al. found that fence placement dominates cost and correctness, which is exactly what x86 stress cannot test.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Newcombe et al., How AWS Uses Formal Methods | 2015, CACM | listed | Should | Industry case for TLA+ before code |
| Vyukov, Relacy Race Detector | 2008-2013, BSD-3 | listed | Should | Cheap, header-only, weak-memory aware; fits `BatchState` gap |
| Luo, Demsky, C11Tester | 2021, ASPLOS (TR) | abstract | Can | Larger model coverage, includes ARM behaviours |
| Kokologiannakis et al., GenMC | repo, Apache-2.0/MIT | abstract | Can | Linux CI job; Windows only via MSYS2 |
| Norris, Demsky, CDSChecker | 2013, OOPSLA | listed | Revisit | Superseded by C11Tester by same group; licence not checked |
| TSan on clang-cl | n/a | unverified | Revisit | Trigger: spike proving it builds on the toolchain |

## Tension with rulings

- None flipped. Q02.2 (FIFO until the full fiber set exists) is consistent with the evidence: no source shows a measured win of stealing over a light lock for frame-sized tasks at 20 workers, and Le et al.'s deque gains are for empty tasks on 2012 hardware. P1364 argues against fibers, which Q02.5 keeps; the TLS hazard is the part to adopt. Q02.4 (no single submit thread) has no counter-evidence in this topic.

## Gaps

- Naughty Dog and Bungie slides/videos were not opened; fiber stack sizes, counter implementation and measured switch costs on current Windows are unverified (W02.0).
- No source found comparing work sharing with work stealing on a priority-laned fiber runtime at 16-24 workers; needs the W02.16 profile first.
- Chase-Lev (SPAA 2005), Blumofe-Leiserson, Singer/Muller, CDSChecker and AWS CACM remain `listed`; their ACM pages were not opened. Destiny renderer slides (PDF over fetch limit): fetch by hand if needed.
- Tracy fiber annotation API, TSan on clang-cl, and Relacy's current C++23 compatibility need a spike.

## Sources

1. Lê, Pop, Cohen, Zappa Nardelli. Correct and Efficient Work-Stealing for Weak Memory Models. PPoPP 2013. https://fzn.fr/readings/ppopp13.pdf
2. Chase, Lev. Dynamic Circular Work-Stealing Deque. SPAA 2005. https://dl.acm.org/doi/10.1145/1073970.1073974
3. Blumofe, Leiserson. Scheduling Multithreaded Computations by Work Stealing. JACM 1999.
4. Huang, Lin, Lin, Lin. Taskflow: A Lightweight Parallel and Heterogeneous Task Graph Computing System. IEEE TPDS 2022. https://arxiv.org/abs/2004.10908 (MIT, per project; not re-checked)
5. Google marl. https://github.com/google/marl (Apache-2.0, archived 2026-04-27)
6. Nishanov. P1364R0 Fibers under the magnifying glass. WG21, 2018. https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2018/p1364r0.pdf
7. Kowalke. Boost.Context, context switch performance. https://www.boost.org/doc/libs/1_87_0/libs/context/doc/html/context/performance.html (BSL-1.0)
8. Gyrling. Parallelizing the Naughty Dog Engine Using Fibers. GDC 2015. https://www.gdcvault.com/play/1022186
9. Genova. Multithreading the Entire Destiny Engine. GDC 2015. https://www.gdcvault.com/play/1022164
10. Tatarchuk. Destiny's Multithreaded Rendering Architecture. GDC 2015. https://www.gdcvault.com/play/1021926 ; slides http://advances.realtimerendering.com/destiny/gdc_2015/Tatarchuk_GDC_2015__Destiny_Renderer_web.pdf
11. O'Donnell. FrameGraph: Extensible Rendering Architecture in Frostbite. GDC 2017. https://www.gdcvault.com/play/1024612
12. Singer, Goldstein, Muller, Agrawal, Lee, Acar. Priority Scheduling for Interactive Applications. SPAA 2020. https://dl.acm.org/doi/10.1145/3350755.3400236
13. Muller, Singer, Goldstein, Acar, Agrawal, Lee. Responsive Parallelism with Futures and State. PLDI 2020. https://dl.acm.org/doi/10.1145/3385412.3386013
14. Muller et al. Responsive Parallelism with Synchronization. PLDI 2023. arXiv 2304.03753
15. Newcombe, Rath, Zhang, Munteanu, Brooker, Deardeuff. How Amazon Web Services Uses Formal Methods. CACM 2015. https://dl.acm.org/doi/10.1145/2699417
16. Vyukov. Relacy Race Detector. https://github.com/dvyukov/relacy (3-clause BSD)
17. Luo, Demsky. C11Tester: A Race Detector for C/C++ Atomics. ASPLOS 2021 (TR). https://arxiv.org/abs/2102.07901
18. Kokologiannakis. GenMC. https://github.com/MPI-SWS/genmc (Apache-2.0 or MIT)
19. Norris, Demsky. CDSChecker. OOPSLA 2013. https://doi.org/10.1145/2509136.2509514 ; TOPLAS 2016 https://doi.org/10.1145/2806886
20. Wolf. Tracy profiler. https://github.com/wolfpld/tracy
