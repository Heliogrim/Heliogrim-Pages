# Crash Handling (Exploration)

**Status**: exploration, written 2026-12-03, waiting for owner review. Nothing here is decided beyond the rulings quoted in section 2. Work chunk [W06.1](../plan/work/diagnostics-and-crash.md), issue [#88](https://github.com/Heliogrim/Heliogrim-Engine/issues/88), [ADR 0008](../adr/0008-in-house-crash-handler.md). W06.2 turns this into the design and plan.

**Prototype**: branch `spike/crash-handler`, commit `888ba6370`, directory `spike/crash-handler/` (local only, throwaway, not for merge). It is a standalone CMake project with two executables, not part of the engine build.

**Scope**: second process, pipe handshake, `MiniDumpWriteDump` from the second process, fiber stack registration, local dump database, symbol store layout, handler size and dump time. Out of scope: W06.2 and W06.3, upload, consent UI, GPU and TDR, Linux, hot-reload patch identity (seam named only, section 7).

## 1. Short answer

The in-house handler is small and works for the hard case. A second process writes a dump of a crash inside a fiber task. The dump holds the stacks of the other fibers too, even though they were parked and not on any thread. The debugger names the crashing function from the local symbol store alone.

- Handler executable 652 800 bytes, client test program 378 880 bytes (RelWithDebInfo).
- Client start-up cost about 21 ms (median), almost all of it spawning the handler and waiting for its pipe.
- Dump time about 50 to 80 ms; dump about 2.1 MB with eight 256 KiB fiber stacks, 57 KB without them.
- The crashing process allocates nothing and takes no lock of ours in the filter. Windows' own exception dispatch before the filter is outside our control (section 6).

Recommendation (section 8): build W06.2 on this shape. The open points for W06.2 are the fiber stack commit size, crash id symbolisation in the handler, and the stack overflow margin.

## 2. Rulings that apply

From the [work page decisions (2026-11-08)](../plan/work/diagnostics-and-crash.md#decisions-2026-11-08), every row touching S04, S05 or S06, quoted:

| ID | Decision |
|---|---|
| Q05.1 | `Result<T, Diagnostic>` at system boundaries only. It shall not affect hot paths in any way, and it shall not make interfaces over-complicated or un-ergonomic. |
| Q04.1 | Own binary trace format plus a Perfetto converter; in-editor viewer waits for S43. The owner also profiles with Radeon Developer Panel (RGP) and AMD uProf, so spans should also be emitted as `VK_EXT_debug_utils` labels so RGP captures show the engine's stage names. |
| Q04.2 | Overwrite oldest with a dropped-count counter. |
| Q04.4 | First OTLP metrics: frame time percentiles, cell count, memory per subsystem, request queue depth. Server and node infrastructure is design-only until the client runs; W04.3 stays behind S58. |
| Q04.3 | Metered runs belong to S59, not S04. Scope as the owner states it: pre-determined, pre-coded or recorded runs with a deterministic time source, checkpointed, compared within tolerance bands rather than bit-perfect, for end-to-end visual and performance regression checks (for example repeating a fixed run after a shader or material change). S04 contributes the trace file and percentiles, S26 the image comparison, S61 the scene fixtures. |
| Q05.2 | Fixes carry text edits in the first version (ASL source, text-form assets). The `Fix` edit variant stays open for record edits once S01 provides record paths. |
| Q06.2 | Crash dumps stay in a local database. Next iteration attaches them to the project's bug and crash reports (issue flow); an upload path is a possible later step, so the design keeps the seam. |
| Q06.1 | In-house crash handler. "Crashpad" in earlier notes was a generic phrase for the need, not Google's library; nothing is vendored. [ADR placeholder](../adr/0008-in-house-crash-handler.md). |

Also from the work page (W06.2, owner 2026-11-24): "local logs and diagnostics keep absolute paths, since the user needs them to find a broken file. Anything that leaves the machine (crash report attachments, Q06.2, and the S04 telemetry export) rewrites paths root-relative (project, engine or user root) first."

Consequences here: no vendored crash library was evaluated (Q06.1); the prototype has no network code and keeps dumps local (Q06.2); `meta.yaml` keeps absolute paths because it never leaves the machine.

## 3. The prototype

```hg-diagram
sequenceDiagram
    participant C as crash-client (engine stand-in)
    participant H as crash-handler
    C->>C: map shared block, create crash and done events
    C->>H: CreateProcess (no window), pid and database root
    H->>H: create pipe hg-crash-pid
    C->>H: hello (protocol version, block name)
    H-->>C: ack
    C->>C: fibers start, each writes its stack range into the block
    Note over C: fault inside crashInFiberTask
    C->>C: filter stores thread id and exception pointers, sets crash event
    H->>H: read block, MiniDumpWriteDump (client pointers), add fiber ranges
    H->>H: write crashes/id/dump.dmp and meta.yaml, copy PDB to symbols/
    H-->>C: done event
    C->>C: TerminateProcess
```

- **Shared block**: one file mapping, created before anything else, fixed layout: magic, client pid, crashing thread id, exception pointers address, a fiber table of 256 entries `{ fiberId, stackBase, stackLimit, taskName[64] }`, annotations (role, engine version, scene) as fixed character arrays. Nothing in it is allocated after start.
- **Fiber registration**: each fiber reads `StackBase` and `StackLimit` from its own `NT_TIB` the first time it runs and writes them into its table entry. This matches the engine scheduler, which creates fibers with `::CreateFiber(default_fiber_stack_size(), ...)` (`Engine.Scheduler/Fiber/Fiber.cpp:26`), so the OS owns the stack memory and the engine does not otherwise know its range.
- **Handler**: waits on the crash event and the client's process handle. On a crash it opens the client with `PROCESS_QUERY_INFORMATION | PROCESS_VM_READ | PROCESS_DUP_HANDLE` and calls `MiniDumpWriteDump` with `ClientPointers = TRUE`. Its memory callback adds each registered fiber stack: the committed, non-guard pages found by `VirtualQueryEx`. A user stream carries the fiber table and annotations as text.
- **Database**: `<root>/crashes/<crashId>/{dump.dmp, meta.yaml}`. `meta.yaml` holds pid, time, exception code and address, thread id, absolute dump path, annotations, the fiber table and the module list (name, path, size, PE time stamp, PDB GUID and age from the CodeView `RSDS` entry).
- **Symbol store**: the handler copies the executable and PDB into the one-tier SymSrv layout: `symbols/crash-client.pdb/<GUID><age>/crash-client.pdb` and `symbols/crash-client.exe/<TimeDateStamp><SizeOfImage>/crash-client.exe`. The debugger found both through `srv*<root>/symbols` with no other path.
- **No dialog, no focus**: every process sets `SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX)` for itself (children inherit it) and runs without a window. No machine-wide WER or registry setting was changed, and no system debugger was installed.

The prototype's `crashId` is a placeholder: FNV-1a 64 over the exception code, faulting module name and offset in that module. The real id hashes normalised top frames (section 8).

## 4. Results

### 4.1 Does `SwitchToFiber` update the stack bounds in `NT_TIB`?

Yes. Microsoft's fiber pages do not say so; the prototype measured it. Main fiber before the switch: base `…340000`, limit `…33b000`; inside fiber 0: base `…a00000`, limit `…9c0000`; main fiber after: identical to before. Every run printed `tibUpdated=1`; a re-run on 2026-12-03 gave the same result. A fiber can therefore read its own range on first launch; no undocumented fiber-data layout is needed.

### 4.2 Are parked fiber stacks in the dump?

Yes, with the memory callback; no without it. Before parking, each of the 8 fibers writes `PARKED-MARKER-<n>-<task>` on its stack. The fault then happens on another fiber.

- With the callback: the debugger's memory search finds markers 0 to 7. A re-run checked by a byte search of `dump.dmp` found the same 8 markers (2 148 160 bytes).
- Same dump flags without the callback: 1 marker, the one on the stack the crashing thread runs.

`MiniDumpWithIndirectlyReferencedMemory` does not pick up the parked stacks by itself; the explicit ranges are required.

### 4.3 Does the symbolised stack name the test function?

Yes. `.ecxr; kb` gives `crashInFiberTask+0x1b`, `taskBody<3>+0x40f`, `fiberEntry+0x13`, then `KERNELBASE`, with symbols only from the local store. `taskBody<3>` is the fiber's task, which is what #88's "names the fiber's parent task" asks for in the engine (section 7). `ntdll` and `KERNELBASE` frames stay unsymbolised because the store holds only our own files.

Toolchain note: the 64-bit `cdb.exe` from the installed Windows SDK fails to start (an ordinal missing in `dbgeng.dll`); the x86 `cdb.exe` opens x64 dumps and was used. W06.3's test must not assume the x64 debugger works.

### 4.4 Measurements

Build RelWithDebInfo, clang-cl. Machine AMD Ryzen 9 5900X (12 cores, 24 threads), Windows 11 build 26300. The machine is shared with other sessions; CPU load was 0 to 12 % at the start; the spread is wide, so treat medians as rough.

| Metric (µs) | Min | Median | Max | n |
|---|---|---|---|---|
| Shared block and events | 45 | 54 | 117 | 12 |
| `CreateProcess` of the handler | 4 132 | 5 050 | 12 000 | 12 |
| Handshake total (spawn to ack) | 19 223 | 20 857 | 31 502 | 12 |
| Client start-up before the crash | 19 635 | 21 358 | 31 919 | 12 |
| Dump time (`MiniDumpWriteDump` in the handler) | 50 855 | 80 067 | 85 122 | 12 |
| Crash event to done event | 51 748 | 81 531 | 86 624 | 12 |

| Dump type | Size (bytes) | Median time (µs) | n |
|---|---|---|---|
| ThreadInfo + FullMemoryInfo + IndirectlyReferencedMemory + fiber ranges | 2 148 384 | 51 183 | 3 |
| Same flags without fiber ranges | 57 435 | 48 990 | 3 |
| `MiniDumpNormal` | 30 529 | 47 774 | 3 |

| File | Bytes |
|---|---|
| `crash-handler.exe` | 652 800 |
| `crash-client.exe` | 378 880 |
| `crash-client.pdb` | 4 595 712 |

- The fiber ranges cost about 2.1 MB for 8 fibers: the whole committed 256 KiB per stack, not just the used part.
- The dump-time medians from the two tables differ (80 ms in the 12-run bench, 51 ms in the 3-run comparison). That is within the noise of the shared machine; the type itself barely changes the time.
- Start-up is dominated by spawning the handler and its pipe set-up, not by the client's own work.

### 4.5 Stack overflow

`--crash=stack-overflow` on a fiber with `SetThreadStackGuarantee` (128 KiB) produced a dump once. It was not benchmarked, and the remaining stack margin inside the filter was not measured.

## 5. What #88 asks and what the prototype shows

| #88 done-when | Prototype |
|---|---|
| Deliberate crash on a fiber: symbolised stack names the test function and the fiber's parent task | Shown for the test function and the task function, in a stand-in program, not the engine scheduler |
| Same site on two builds gives the same crash id; another site differs | Not shown: placeholder id only; needs symbolisation (section 8) |
| Hot-reloaded module records patch identity and symbolises | Not shown: out of scope; seam in section 7 |
| Headless server crash writes a dump without a window or GPU | Shown for the stand-in (console program, no window); not for the engine's server role |

## 6. Allocation and locks in the crashing process

The rule: no allocation and no locks in the crashing process's exception path.

- **Filter** (`SetUnhandledExceptionFilter`): writes the thread id and exception pointers address into the shared block, `SetEvent`, `WaitForSingleObject` on the done event (30 s), `TerminateProcess`. No heap, no lock of ours.
- **Violation, spike only**: the filter also calls `QueryPerformanceCounter` and `WriteFile` to a pre-opened timing file from a stack buffer, for the measurement. It allocates nothing but is extra I/O; W06.3 drops it.
- **Outside our control**: Windows' exception dispatch runs before the filter and may take loader or heap locks. A crash while another thread holds the loader lock was not tested. Microsoft documents that `SetUnhandledExceptionFilter`'s filter runs on the faulting thread, which "can affect the exception handler's ability to recover from certain exceptions, such as an invalid stack" ([SetUnhandledExceptionFilter](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-setunhandledexceptionfilter)).
- **Stack overflow**: the filter runs on the overflowed stack inside the 128 KiB guarantee. It worked once; the margin is unmeasured.
- **Start-up** (not the exception path): the client allocates while spawning the handler and building the command line. That is acceptable at boot.

The handler, not the crashing process, does all reading, `VirtualQueryEx`, dump writing and file I/O. That follows Microsoft's advice to call `MiniDumpWriteDump` "from a separate process if at all possible" because of loader deadlocks, and to serialise DbgHelp calls ([MiniDumpWriteDump](https://learn.microsoft.com/en-us/windows/win32/api/minidumpapiset/nf-minidumpapiset-minidumpwritedump)).

## 7. Seams

- **Upload (Q06.2)**: the database entry is the unit. A later issue-flow attachment or upload reads `crashes/<id>/`, rewrites paths root-relative on the way out (paths ruling), and needs no change in the crashing process. The prototype has no network code.
- **Observability rings (W04.1)**: the [observability design](observability-design.md) (written 2026-12-03, not yet accepted by the owner, so this contract may change) puts all trace rings in one tagged allocation at init (section 7 there) and leaves the crash ring to W06.2. The handler can add that one range to the dump the same way it adds fiber stacks, and read the last N records from the dump offline, so the crashing process copies nothing. Not prototyped; W06.1 does not depend on it.
- **Parent task**: the engine's `Fiber` block holds the bound `task` delegate (`Engine.Scheduler/Fiber/Fiber.hpp`). The fiber table entry can carry a pointer to it, or a static task name, updated with one store at launch and resume. The handler reads it from the dump, not from the crashing process.
- **Hot-reload patch identity (S48)**: name only. The module list already records PDB GUID and age per loaded module, so a patched module is just another module with its own symbols. The patch id would be one more annotation slot.

## 8. Recommendation for W06.2

Build W06.2 on this shape: a pre-allocated shared block; a filter that only signals and waits; `MiniDumpWriteDump` with client pointers and explicit fiber ranges in the handler; a `crashes/<id>/` database; and a SymSrv one-tier symbol store keyed by PDB GUID and age. Proposals for the owner's ruling in W06.2, not part of that shape: one handler process per engine process, spawned at boot (point 7); the handler waiting on the pipe and the client process together (point 3); the crash id computed with DbgHelp in the handler (point 2). Points W06.2 must settle:

1. **Fiber stack commit size**: `CreateFiber(size, …)` commits the whole stack, so every pooled fiber adds its full size to the dump. `CreateFiberEx` with a small commit and a larger reserve would make the committed pages track real use. That changes the scheduler, so it needs a ruling in W06.2. The fallback is to include only the range from the saved stack pointer to `StackBase`, but Windows does not document where a parked fiber's saved context lives.
2. **Crash id**: the handler needs symbols to normalise the top frames to module and function names, so a proposal is that it loads DbgHelp with the local store after writing the dump (owner ruling in W06.2; symbolising offline in a tool is the alternative). That proves "same id on two builds" and "another site differs" (#88).
3. **Handshake failure**: the prototype's handler blocks in `ConnectNamedPipe` if the client dies before it connects (marked as a shortcut in `CrashHandler.cpp`). Proposal for the owner's ruling: the real handler waits on the pipe and the client process together.
4. **Stack overflow**: measure the filter's margin under the guarantee, and decide whether a vectored handler is needed for overflow.
5. **Loader lock**: test a crash while another thread holds the loader lock, since that is the documented failure case for dumps.
6. **Start-up cost**: about 21 ms at boot, mostly spawning the handler. It can overlap with the rest of boot because the client only waits for the ack.
7. **Handler per process**: proposal for the owner's ruling: one handler process per engine process (editor, client, server), spawned at boot. A shared handler for several engine processes is the alternative; the prototype only tried one per process.
8. **Bounded database**: #88 asks for a "bounded local dump database". The prototype has no retention or size cap; W06.2 must choose the bound (count, total size or age) and what is dropped first. No value is proposed here.
9. **Platform guard**: the engine-side client keeps `Engine.Crash/Client.hpp` free of Win32 types. The Win32 calls live in the client's `.cpp` with the Win32 headers in their own `#ifdef WIN32` block, as in `Thread.cpp`; on other platforms the client is a no-op until the Linux handler exists (out of scope). `Support.Crash.Win32` and its tests are Win32-only targets and guarded as such.
10. **Naming**: "Service" is reserved for parts detached from the engine loop. The handler process qualifies, since it runs outside the engine process, but the work page already names it `Heliogrim-CrashHandler`; this page keeps "crash handler" and does not propose a "...Service" name. The in-process `CrashClient` lives in the engine process, so it is not a Service.

## 9. Sources

- [MiniDumpWriteDump](https://learn.microsoft.com/en-us/windows/win32/api/minidumpapiset/nf-minidumpapiset-minidumpwritedump): access rights, separate process advice, DbgHelp single-threaded.
- [MINIDUMP_EXCEPTION_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/api/minidumpapiset/ns-minidumpapiset-minidump_exception_information): `ClientPointers`.
- [MINIDUMP_TYPE](https://learn.microsoft.com/en-us/windows/win32/api/minidumpapiset/ne-minidumpapiset-minidump_type): flag effects on size.
- [Fibers](https://learn.microsoft.com/en-us/windows/win32/procthread/fibers), [SetThreadStackGuarantee](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setthreadstackguarantee).
- [SetErrorMode](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-seterrormode): per process, inherited by children.
- [Symbol store folder tree](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/symbol-store-folder-tree), [symbol storage format](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/symbol-storage-format).
- Not confirmed from Microsoft's pages, shown by the prototype instead: `SwitchToFiber` updates `NT_TIB` stack bounds (4.1); memory callback ranges reach the dump (4.2); the GUID-plus-age and time-stamp-plus-size folder names resolve with `srv*` (3).
- [Research page, tooling section 6](../plan/sources/research-tooling.md).
