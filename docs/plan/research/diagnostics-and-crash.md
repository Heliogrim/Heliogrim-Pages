# Research: Diagnostics, Observability and Crash Handling

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/diagnostics-and-crash.md) and [work packages](../work/diagnostics-and-crash.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves **W06.1** (crash handler prototype), **W06.2/W06.3** (design, implementation), **W04.1/W04.2** (span API, trace format, viewer), **W04.3** (OTLP), Q04.1, Q04.2, Q04.4, Q06.1, Q06.2.

Skipped as closed:

- **S05 diagnostics** (W05.1 to W05.4): [diagnostics design](../../architecture/diagnostics-design.md) accepted, `Engine.Diagnostics` merged (PRs #188, #190). W05.3 (storage, importers, editor) is plain migration work, no research needed.
- [Observability exploration](../../architecture/observability-exploration.md): goals, fiber-local context, per-lane SPSC rings, inactive gate, rdtsc, macro-free API, three build tiers. Not re-researched; this page only checks formats and existing tools against it.
- Earlier crash facts (Crashpad design, `MiniDumpWriteDump` advice) live in [research-tooling section 6](../sources/research-tooling.md); the Microsoft pages are re-opened here because they back **Should** verdicts. OTel logs data model was `[U]` in [research-editor-quality](../sources/research-editor-quality.md) and is now opened.

Rulings respected (no flips): in-house crash handler, nothing vendored (Q06.1); `Result<T, Diagnostic>` at boundaries only (Q05.1); own binary trace format plus Perfetto converter, spans also as `VK_EXT_debug_utils` labels for RGP (Q04.1); overwrite-oldest rings (Q04.2); crash dumps stay local, upload seam kept (Q06.2); no licensed/paid software.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Crash capture topology | Out-of-process handler calling `MiniDumpWriteDump` from the helper process; in-process filter does only signalling | In-process dedicated dump thread as last-resort fallback | WER `LocalDumps` as a zero-code safety net for dev machines | Vectored handler as the primary hook; `SetUnhandledExceptionFilter`-only in-process dumping |
| Stack overflow and fibers | `SetThreadStackGuarantee` per fiber/worker; handler never runs on the crashing stack | Reserved emergency thread that the filter wakes | `_resetstkoflw` recovery (not needed, we terminate) | Recovering and continuing after stack overflow |
| Dump content | `MiniDumpWithThreadInfo`, `WithUnloadedModules`, `WithProcessThreadData`, `WithDataSegs`, user streams, callback-selected ranges (fiber stacks) | `WithIndirectlyReferencedMemory` for dev tier | `WithFullMemory` on explicit request | Full memory by default (size, privacy) |
| Symbols | PDB per build in a SymStore-layout store (name/GUID+age); `_NT_SYMBOL_PATH` for devs | Compress and serve over plain HTTP | Source indexing (SRCSRV) | Third-party symbol-server products |
| GPU crash (Vulkan) | `VK_EXT_device_fault` (ratified, multi-vendor) plus `VK_EXT_debug_utils` labels | `VK_NV_device_diagnostic_checkpoints`, AMD buffer markers behind a driver check | NV Aftermath SDK and AMD RGD once licence is read and owner agrees | Any vendor SDK vendored into the repo |
| Trace format | Own binary file; Chrome JSON `X`/`B`/`E`/`C`/`M`/flow events as converter target | Perfetto TrackEvent protobuf as second exporter | Perfetto SDK embedded (size, build) | Chrome JSON as the primary capture format |
| Profiler integration | Tracy as optional, build-flagged dev tool; BSD-3 | Tracy-style fiber and GPU-calibration API shape as design reference | Tracy as the in-editor viewer replacement | Tracy as the only viewer (owner uses RGP/uProf; fibers opt-in cost) |
| Structured log and OTLP | OTel LogRecord field set as schema; OTLP/HTTP JSON or protobuf for servers | Hand-written minimal OTLP/HTTP-JSON encoder | OpenTelemetry C++ SDK (not verified here) | gRPC transport for OTLP in the first cut |
| In-engine markers | Static-name RAII span, TSC timestamp, per-lane ring, tier-gated | Calibrated GPU timestamps for GPU lanes | Sampling tier | Allocation-per-event or string-formatting markers |

## 1. Crash capture on Windows  (Serves: W06.1, W06.2, Q06.1)

- **Microsoft's own guidance** is to call `MiniDumpWriteDump` from a separate process, especially when the target is unstable; a loader deadlock is named as one side effect of in-process calls. If in-process is unavoidable, use a dedicated thread so the crashing stack cannot be exhausted. The calling thread's stack may not be valid unless the exception pointers are passed. All DbgHelp calls are single-threaded, so concurrent crashes (several workers faulting) need one lock in the handler.
- For an out-of-process dump, `MINIDUMP_EXCEPTION_INFORMATION.ClientPointers = TRUE` tells DbgHelp the `EXCEPTION_POINTERS` live in the target's address space. This is the hook our client filter needs: it passes the thread id and pointer, the handler dumps with `ClientPointers = TRUE`.
- **Vectored handlers** run in registration order after the debugger's first chance and before unwinding, regardless of frame. That makes them see every first-chance exception, including ones the app handles by SEH. Tracy deliberately avoids a vectored handler for this reason and uses `SetUnhandledExceptionFilter` (read from source). Verdict: unhandled-exception filter plus a vectored handler only for selected fatal codes (stack overflow, access violation in a registered no-throw region), not as a general hook.
- **WER LocalDumps** (`HKLM\...\Windows Error Reporting\LocalDumps`, per-app subkey): `DumpFolder`, `DumpCount` (default 10, oldest replaced), `DumpType` 0 custom / 1 mini / 2 full, `CustomDumpFlags` (default `0x121`). Needs admin to enable, off by default, explicitly "not supported for apps doing their own custom crash reporting". It cannot add our annotations or fiber stacks, so it is only a fallback for machines where our handler failed to start.
- **Sentry's backend matrix** (docs): `crashpad` and `native` are out-of-process; `breakpad` and `inproc` are in-process and "can't send a crash immediately", they save and upload at next launch. This matches the topology choice; it says nothing about our in-house design.
- Crashpad (Apache-2.0) remains the reference design for the pipe handshake, bounded database and annotations; we only read it. Its licence would permit vendoring, but the ruling is in-house.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| MiniDumpWriteDump, Microsoft Learn | 2024 | full | **Should** | Primary guidance: separate process, dedicated thread fallback, single-threaded DbgHelp |
| MINIDUMP_EXCEPTION_INFORMATION, Microsoft Learn | 2024 | full | **Should** | `ClientPointers` is the out-of-process contract |
| Vectored Exception Handling, Microsoft Learn | 2025 | full | **Can** | Order and scope documented; broad scope makes it a poor primary hook |
| Collecting User-Mode Dumps (WER), Microsoft Learn | 2025 | full | **Revisit** | Free safety net; trigger: handler start failures seen in playtests |
| Crashpad Overview Design, Chromium | n/d | abstract (via [research-tooling](../sources/research-tooling.md#6-crash-handling-and-diagnostics)) | **Can** | Reference architecture only; not vendored by ruling |
| Sentry Native backends doc | 2026 | abstract | **Can** | Confirms in-process vs out-of-process tradeoff |
| Tracy `TracyProfiler.cpp` crash filter | master | abstract (first 100k chars) | **Can** | Evidence for UEF over vectored; also a conflict risk, see Tension |

## 2. Stack overflow and fiber stacks  (Serves: W06.1 fiber registration, W06.2)

- `SetThreadStackGuarantee` sets the minimum stack still available while an `EXCEPTION_STACK_OVERFLOW` is handled; it cannot shrink, and cannot exceed the reserved size. For a fiber, call it after the first `SwitchToFiber` into that fiber; the value then follows the fiber across threads. Our fibers are custom, so the guarantee applies to the worker threads and any OS-fiber-backed contexts; custom stacks need their own guard page and a stack-bounds registration with the handler.
- With the handler out of process, stack overflow in the target needs no recovery code in the target: the filter only needs a few KB to signal the helper and spin or sleep. That is the strongest argument for out-of-process on a fiber engine.
- `MiniDumpWriteDump` captures thread stacks it knows about from the OS. Fiber stacks that are not the running one are plain heap or mapped memory; they are only included if the dump callback (`MINIDUMP_CALLBACK_INFORMATION`) or the include-memory options add their ranges. The exploration's `registerFiberStacks(span<StackRange>)` maps to this callback. Whether DbgHelp walks a non-thread stack is not documented: needs the W06.1 prototype (the handler may need to synthesise a `CONTEXT` per fiber and a user stream).
- `MiniDumpWithThreadInfo`, `WithUnloadedModules` (hot-reload patch DLLs), `WithProcessThreadData`, `WithDataSegs` (globals for registries) and `WithIndirectlyReferencedMemory` (dev tier, size grows) are the flags worth testing; `WithFullMemory` is "very large" per the docs and has privacy cost.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| SetThreadStackGuarantee, Microsoft Learn | 2025 | full | **Should** | Documented per-fiber and per-thread guarantee |
| MINIDUMP_TYPE, Microsoft Learn | 2026 | full | **Should** | Complete flag list and size warnings for the dump profile |
| MiniDumpWriteDump callback section | 2024 | full | **Should** | Range selection is how fiber stacks get in; feasibility unmeasured |

## 3. Symbols and symbolication  (Serves: W06.2, S53 upload)

- Microsoft's model: a **symbol store** is files plus an index keyed by unique parameters (timestamp and image size for images; GUID and age for PDBs), populated by `SymStore`; debuggers find files through `SymSrv` via the symbol path string. Page opened is the overview only; layout details (`name/GUID+age/name`), transactions and compression are on the linked SymStore pages, which were not read (404 on the direct SymStore page).
- Consequence for us: the build (S53) runs `symstore add` (or an equivalent writer; the layout is simple enough that a script can produce it) after linking; dumps record module name, GUID, age and our patch identities; the offline step is WinDbg/`cdb`/DbgEng or `dbgeng` through `_NT_SYMBOL_PATH`. A crash ID from normalised top frames needs the symbolised stack, so the handler either symbolises locally using the dev machine's PDBs, or the ID is computed offline.
- Local-only dumps (Q06.2) means the developer's own build output is usually enough; a symbol store only matters for playtest builds. Do not build symbol-server infrastructure before there is a second machine.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Symbol Servers and Symbol Stores, Microsoft Learn | 2025 | abstract | **Should** | Defines the store/SymSrv/SymStore split and keys |
| Using SymStore (layout, compression) | n/d | listed | **Revisit** | 404 on fetch; read before W06.2 fixes the layout |

## 4. GPU crash diagnostics (Vulkan)  (Serves: W06.2 scope; not currently a chunk)

- **`VK_EXT_device_fault`** (Khronos, ratified; extension 342, revision 2; promoted to `VK_KHR_device_fault`; contributors AMD, ARM, Google, IMG, NVIDIA, Valve, contact Samsung): after `VK_ERROR_DEVICE_LOST`, `vkGetDeviceFaultInfoEXT` returns fault counts, address-fault records (read/write/execute invalid, instruction-pointer categories), vendor info and an optional vendor binary crash dump with a versioned header. Page fetched does not detail member semantics; driver coverage on RDNA3/Ada not verified. It is the only vendor-neutral path and needs no SDK, so it fits the no-vendored-SDK rule.
- **`VK_NV_device_diagnostic_checkpoints`**: `vkCmdSetCheckpointNV` marks the command stream, `vkGetQueueCheckpointDataNV` returns the last markers that passed implementation-defined stages. Not ratified, NVIDIA-only; sync2 variants exist. Cheap to wrap behind a capability check, useful to localise a render-graph pass.
- **NVIDIA Nsight Aftermath**: SDK for Vulkan and D3D12 that produces GPU crash mini-dumps on exception or TDR, with markers, MMU-fault-to-shader correlation, opened in Nsight Graphics (landing page, version 2026.3). The licence text sits on a separate "Copyright and Licenses" page that could not be opened, the samples repo shows no LICENSE file, and the SDK guide PDF 404ed. Treat as proprietary, redistribution terms unknown. Under the owner rule this means **no vendoring**; dumps written by the driver through `VK_EXT_device_fault` vendor binary remain usable with vendor tools installed on the developer's machine.
- **AMD Radeon GPU Detective (RGD)**: command-line analyser (v1.6.3, 2026-06; MIT on GitHub) for AMD driver crash dumps; Vulkan and DX12; needs Adrenalin 25.10.2+, Windows 11, RX 7000/9000 and RDNA 3.5 iGPUs; capture is driven through Radeon Developer Panel; app markers are optional but make the marker tree readable, and unnamed resources appear as NULL in the page-fault timeline. MIT tool, not a library we link: it fits the owner's existing RGP workflow. Marker/naming hygiene is therefore a free benefit of Q04.1's `VK_EXT_debug_utils` labels.
- Takeaway for the design: route all GPU-fault handling through one `GpuFaultReport` seam: on `DEVICE_LOST` call `vkGetDeviceFaultInfoEXT`, write the vendor binary into the same dump database as an extra file, and annotate the CPU dump with the last debug-utils label and the render-graph pass. No SDK in the build.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| VK_EXT_device_fault, Vulkan refpage | 2023 rev 2 | abstract | **Should** | Ratified, multi-vendor, no SDK; member detail unread |
| VK_NV_device_diagnostic_checkpoints, Vulkan refpage | 2018 | abstract | **Can** | NV-only, unratified, but small and SDK-free |
| Nsight Aftermath landing and docs index | 2026 | abstract | **Revisit** | Strong tooling, licence unread; trigger: owner reads licence text and accepts redistribution terms |
| Radeon GPU Detective (gpuopen + GitHub, MIT) | 2026 | abstract | **Can** | Dev tool, matches owner's AMD workflow; no engine code beyond markers |

## 5. Trace and log formats  (Serves: W04.1, W04.2, W04.3, Q04.1, Q04.4)

- **Chrome JSON trace events** are importable by the Perfetto UI: `B`/`E`/`X` slices, `I` instants, `C` counters, `M` thread/process names, `s`/`t`/`f` flows. Limits: duration events must nest properly, otherwise they land on an overflow track (use async events); Perfetto does not replicate `chrome://tracing` quirks. Fibers that migrate threads break per-thread nesting, so the converter should emit one synthetic track per fiber or per job lane, not per thread. This confirms Q04.1: own binary capture, JSON as a converter target. (The original Trace Event Format Google Doc did not load; behaviour taken from Perfetto's import page.)
- **Perfetto** (Apache-2.0 core, some Chromium-derived BSD-3 files): `TRACK_EVENT` C++ SDK with compile-time categories, "slow"/"debug" tags disabled by default, interned names, custom tracks (an event may begin and end on different threads), flows, counters. The docs make no overhead claim. Embedding the SDK pulls protobuf and a tracing service; our rings already exist, so only the protobuf wire encoding of TrackEvent is interesting as a second exporter.
- **Tracy** (BSD-3-Clause, 2017-2026): manual states **2.25 ns per zone (start plus end)** measured in an etcpak benchmark (16.7M zones, rdtsc timestamps, 32-byte events in a 128-item buffer); hardware not given on the page read, so non-transferable. Default off (`TRACY_ENABLE`, any definition turns it on), `TRACY_ON_DEMAND` only profiles while a server is connected at extra per-event cost, otherwise events accumulate in memory "up to a couple of gigabytes". **Fibers** are opt-in (`TRACY_FIBERS`): `TracyFiberEnter(name)` on every fiber start/resume, `TracyFiberLeave` on return to thread code, names are unique `const char*`; zones may then end on a different thread. **Vulkan**: `TracyVkContextCalibrated` with `VK_EXT_calibrated_timestamps`, or host-calibrated variant with `VK_EXT_host_query_reset` and `QUERY_PERFORMANCE_COUNTER` on Windows. A client crash handler (UEF on Windows, signals on Linux) is installed after the server handshake. Tracy answers the fiber-lane viewer need today but the owner profiles with RGP and uProf, so it is an optional dev export, not the engine's capture path.
- **OpenTelemetry**: OTLP 1.11.1, traces/metrics/logs **stable**, profiles in development. Transports: gRPC (4317), HTTP/protobuf (4318, `/v1/traces|metrics|logs`), HTTP/JSON (same paths; hex trace and span ids, integer enums, 64-bit ints as strings). Servers must accept `none` and `gzip`. A hand-written HTTP/JSON encoder for the four first metrics in Q04.4 avoids gRPC and the OTel C++ SDK. The Logs Data Model (stable) fixes the field set: Timestamp, ObservedTimestamp, TraceId, SpanId, TraceFlags, SeverityText, SeverityNumber (TRACE 1-4 to FATAL 21-24), Body (AnyValue), Resource, InstrumentationScope, Attributes, EventName. Use it as the log ring's record schema.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Perfetto: Importing other formats | 2026 | full | **Should** | Defines the exact JSON subset the converter must emit; flags nesting limit |
| Perfetto: Track events (C++ SDK) | 2026 | full | **Can** | Good API reference (categories, flows, tracks); no overhead number |
| Perfetto repo LICENSE | 2026 | full | **Can** | Apache-2.0 with a few BSD-3/PD files; vendoring would be permitted, size unmeasured |
| Tracy manual (v0.15, .tex, first 200k of 449k chars) | 2026 | abstract | **Can** | 2.25 ns/zone claim, fibers, calibrated Vulkan; rest unread |
| Tracy LICENSE | 2026 | full | **Can** | BSD-3-Clause, permitted |
| OTLP specification 1.11.1 | 2026 | full | **Should** | Stable transports and JSON mapping for W04.3 |
| OpenTelemetry Logs Data Model | 2026 | full | **Should** | Stable field set for the structured log record |
| Chrome Trace Event Format (Google Doc) | n/d | listed | **Can** | Doc did not render; Perfetto import page substitutes |

## 6. Low-overhead in-engine markers  (Serves: W04.1)

- Evidence for cost per scope: Tracy's 2.25 ns per zone with TSC timestamps and a 32-byte event is the only measured figure found; it supports the exploration's gate-plus-ring design as achievable, but it is a single benchmark on unspecified hardware. The topic page already says to measure our own gate overhead (W04.1 micro-benchmark); this stays open.
- Design pressure from the formats: static names (interned or `const char*` identity) keep events at 32 bytes or less; fiber enter/leave events are needed as first-class records (Tracy needs them on every switch, which is the cost it flags as opt-in); GPU timestamps need calibration to the CPU clock or the lanes drift.
- Perfetto's category model (compile-time categories, "slow" tag off by default, lambdas only evaluated when enabled) is a clean precedent for the three build tiers; conditional argument evaluation is the cheap part to copy.
- Overflow policy (overwrite oldest, count dropped) has no external evidence either way; ruled already (Q04.2).

## Tension with rulings

- **Q04.1 (own format + Perfetto converter) vs Tracy**: no conflict, but if a Tracy export is added later it must not install Tracy's crash handler alongside ours. Tracy installs `SetUnhandledExceptionFilter` after connecting and restores the previous one on disconnect; our filter must either chain or Tracy must be built with `TRACY_NO_CRASH_HANDLER`.
- **Out-of-process dumps vs fiber stacks**: ruling (in-house, out-of-process, fiber stack registration) assumes DbgHelp can include and walk non-thread stacks. Evidence says the memory can be added but not that the walker follows it; W06.1 is the right place to test, not a reason to flip.

## Gaps

- Aftermath licence and redistribution terms (page unopened) and the SDK guide (404); Vulkan extension list for Aftermath not read.
- `VK_EXT_device_fault` member semantics and actual driver coverage on RDNA3/Ada; `VK_KHR_device_fault` promoted status not opened.
- SymStore on-disk layout, compression, and a script-based store writer; DbgEng-based offline symbolisation not researched.
- Tracy manual remainder (250k chars unread), on-hardware overhead; Perfetto TrackEvent protobuf size per event; no engine-published numbers for fiber-aware tracing (a GDC fiber-profiling talk would be worth a later search).
- Chrome Trace Event Format spec could not be read directly.
- Behaviour of the handler during a TDR and a GPU hang that is not a CPU exception (no CPU crash exists to trigger the filter): needs a watchdog design.

## Sources

1. Microsoft. MiniDumpWriteDump function. Microsoft Learn, 2024. https://learn.microsoft.com/en-us/windows/win32/api/minidumpapiset/nf-minidumpapiset-minidumpwritedump
2. Microsoft. MINIDUMP_TYPE. Microsoft Learn, 2026. https://learn.microsoft.com/en-us/windows/win32/api/minidumpapiset/ne-minidumpapiset-minidump_type
3. Microsoft. MINIDUMP_EXCEPTION_INFORMATION. Microsoft Learn, 2024. https://learn.microsoft.com/en-us/windows/win32/api/minidumpapiset/ns-minidumpapiset-minidump_exception_information
4. Microsoft. Collecting User-Mode Dumps. Microsoft Learn, 2025. https://learn.microsoft.com/en-us/windows/win32/wer/collecting-user-mode-dumps
5. Microsoft. Vectored Exception Handling. Microsoft Learn, 2025. https://learn.microsoft.com/en-us/windows/win32/debug/vectored-exception-handling
6. Microsoft. SetThreadStackGuarantee. Microsoft Learn, 2025. https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setthreadstackguarantee
7. Microsoft. Symbol Server and Symbol Stores. Microsoft Learn, 2025. https://learn.microsoft.com/en-us/windows/win32/debug/symbol-servers-and-symbol-stores
8. Chromium. Crashpad Overview Design. https://chromium.googlesource.com/crashpad/crashpad/+/HEAD/doc/overview_design.md (Apache-2.0; read only, see [research-tooling](../sources/research-tooling.md))
9. Sentry. Native SDK backends. https://docs.sentry.io/platforms/native/configuration/backends/
10. Khronos. VK_EXT_device_fault. Vulkan refpages. https://docs.vulkan.org/refpages/latest/refpages/source/VK_EXT_device_fault.html
11. Khronos. VK_NV_device_diagnostic_checkpoints. Vulkan refpages. https://docs.vulkan.org/refpages/latest/refpages/source/VK_NV_device_diagnostic_checkpoints.html
12. NVIDIA. Nsight Aftermath SDK. https://developer.nvidia.com/nsight-aftermath and https://docs.nvidia.com/nsight-aftermath/index.html (proprietary, terms unread; samples at https://github.com/NVIDIA/nsight-aftermath-samples, no LICENSE seen)
13. AMD GPUOpen. Radeon GPU Detective. https://gpuopen.com/rgd/ and https://github.com/GPUOpen-Tools/radeon_gpu_detective (MIT)
14. Taudul, B. Tracy Profiler, manual (tracy.tex) and TracyProfiler.cpp. https://github.com/wolfpld/tracy (BSD-3-Clause)
15. Google. Perfetto: Track events. https://perfetto.dev/docs/instrumentation/track-events (Apache-2.0 code, CC BY 4.0 docs)
16. Google. Perfetto: Other trace formats. https://perfetto.dev/docs/getting-started/other-formats
17. Google. Perfetto LICENSE. https://github.com/google/perfetto (Apache-2.0 with exceptions)
18. OpenTelemetry. OTLP Specification 1.11.1. https://opentelemetry.io/docs/specs/otlp/
19. OpenTelemetry. Logs Data Model. https://opentelemetry.io/docs/specs/otel/logs/data-model/
20. Google. Trace Event Format. https://docs.google.com/document/d/1CvAClvFfyA5R-PhYUmn5OOQtYMH4h6I0nSsKchNAySU (not readable)
