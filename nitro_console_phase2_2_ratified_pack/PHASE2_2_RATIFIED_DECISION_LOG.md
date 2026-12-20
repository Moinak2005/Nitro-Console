# Nitro Console — Phase 2.2 Ratified Architecture Decision Log

**Status:** OWNER-RATIFIED — 20 December 2026. These decisions govern the Phase 2.2 correction pass. They are architectural decisions, not evidence that Nitro has already implemented or runtime-validated them.

**Ratification scope:** Decisions 1–7 and 9–10 are approved. Decision 8 is explicitly deferred until M4. The v1 minimum Windows release must be selected and documented before M4 memory-API implementation begins; M1–M3 must not depend on `VirtualAlloc2` or `MapViewOfFile3`.

## Decision 1 — One process-lifetime native runtime owner

Introduce `NitroHostRuntime.dll`, loaded once by the existing C# application. It is the sole owner of the public host C ABI, session-handle registry, profile-module loader/reference counts, process-wide capability discovery, and one process-wide `ProcessExceptionDispatcher`/VEH registration. `NitroCore` is the shared C++20 service framework hosted by this runtime; it must not be duplicated as independent process-wide state in every profile DLL.

A profile DLL (for example, `NitroCore.PS1.dll`) is a plugin. It owns its console-specific hardware implementation and per-session profile context. It must not register/unregister VEH handlers, export duplicate public `Nitro_*` host APIs, own public `NitroSessionHandle` tokens, or instantiate duplicate process-wide dispatchers.

**Lifetime:** load `NitroHostRuntime.dll` → call `Nitro_Initialize` → query/load profile plugins on demand → create and run sessions → stop/destroy sessions → unload a profile after its last session and all calls/readers have quiesced → call `Nitro_Shutdown` → unload the runtime DLL. No nontrivial initialization or teardown is performed in `DllMain`.

The public header is `native/include/nitro/nitro_core_abi.h`. The internal plugin contract is `native/include/nitro/nitro_profile_api.h`. Only the runtime exports the public host API; each plugin exports `NitroProfile_QueryApi` for the separate internal function-table ABI.

## Decision 2 — Multiple sessions and profile-module loading

The native runtime supports multiple independent sessions. Sessions using the same profile share one loaded profile module but have independent session contexts. Different profile modules may be loaded concurrently when sessions require them. A profile module is unloaded only after its final session is destroyed and all API calls, callbacks, worker activity, and fault readers that could enter it have quiesced.

The v1 product UI may choose to expose only one active gameplay session. That UI policy does not weaken native M2/M3 concurrency tests.

**M3 minimum:** run two sessions of one stub profile concurrently, then two different stub profiles concurrently. Verify isolation, callback routing, profile reference counts, VEH/range routing, and unload safety before claiming cross-profile isolation.

## Decision 3 — Opaque session handles

Use `uint64_t NitroSessionHandle`; zero is invalid. Handles are opaque tokens, never pointers. The runtime validates them through a generation-safe registry (monotonic allocation or index-plus-generation) with documented wrap handling so a stale handle cannot alias a newly created session.

## Decision 4 — ABI version representation

Use a packed `uint32_t`: high 16 bits are major, low 16 bits are minor. A major mismatch is fatal. A higher minor is accepted only under documented append-only compatibility and feature checks. Every public struct begins with `struct_size` and `abi_version`; accept larger append-only structs, reject structures smaller than the required prefix, and never write beyond the caller-provided `struct_size`.

## Decision 5 — Destroy contract

`Nitro_DestroySession` returns `NitroResult`. `NITRO_OK` guarantees that the handle is invalid; session workers have joined; callbacks and in-flight calls/fault readers are quiescent; no profile code can be entered for that session; and session-owned resources are released. If the runtime cannot prove these conditions, it returns an error and must keep the owning profile module/runtime loaded. A stale or already-destroyed handle returns `NITRO_ERROR_INVALID_HANDLE`.

## Decision 6 — Callback model

Retain log, performance, runtime-error, and state-changed callbacks. They may originate on native worker threads and must run without internal locks held. UTF-8 callback strings are borrowed and valid only for the callback duration. The C# host roots delegates and `user_data` until destroy completes and queues UI work asynchronously; native code never synchronously waits for the UI dispatcher. No callback may occur after `Stop` returns, and no callback or profile code may occur after `Destroy` returns. A callback must not synchronously call Stop or Destroy; it queues that request for execution after callback return.

## Decision 7 — API concurrency and error behavior

- `Nitro_GetAbiVersion`: stateless and thread-safe.
- `Nitro_ProbeTitleMetadata`: stateless with respect to emulation sessions; it may temporarily load the named profile plugin, and does not initialize guest hardware.
- `Nitro_GetLastError`: reads the calling native thread's error slot; zero selects the thread-local host/global slot. Asynchronous worker errors are delivered through callbacks.
- Viewport resize, input state, and runtime settings: validate then enqueue ordered per-session commands.
- Save/load state: serialized synchronous calls in ABI v1; the host must call them off the UI thread.
- Start, pause, stop, and destroy: serialized through the per-session state machine. Destroy cannot race another call on the same handle.
- Never hold the global handle-registry lock while running profile code or invoking callbacks.

## Decision 8 — Minimum Windows release and memory APIs (DEFERRED TO M4)

No minimum Windows release is selected by this Phase 2.2 ratification. Before M4 memory-API implementation, the project owner must choose and document a single v1 minimum supported Windows release. At runtime, detect actual availability of `VirtualAlloc2` and `MapViewOfFile3`; use a separately tested fallback where supported or report a clear unsupported capability. Do not infer availability from an OS marketing name. M1–M3 use ordinary supported loader/thread/ABI primitives and must not depend on these APIs.

## Decision 9 — CPU-only graphics presentation

`SoftwareFramePresenter` consumes a CPU-owned framebuffer with explicit pixel format, width, height, pitch, and ownership/lifetime rules. Producing and presenting that frame must not require Vulkan, D3D12, shaders, a GPU device, or GPU upload. GPU upload is an optional acceleration path. A GDI/DIB implementation is an M6 candidate, not yet a completed implementation.

## Decision 10 — Test fixture provenance

Add `NitroConsole_TestManifest.md` before M5–M10. Every fixture records a stable ID, exact filename or deterministic generation recipe, SHA-256, provenance/author/commit, license and redistribution status, expected state/frame/audio output, runner/version, platform requirements, tolerances, tested Nitro commit, and result evidence. Prefer generated diagnostic patterns and original Nitro homebrew. Do not commit proprietary BIOS/firmware, encryption keys, commercial game data, or unclear-license binaries.

## Authoritative M1–M10 execution gates

1. **M1 — Public ABI/runtime/plugin-boundary PoC:** compile the same public header as C and C++; compile the internal profile header; assert every public structure size/offset; build `NitroHostRuntime.dll`; verify public exports with `dumpbin /exports`; load/resolve via .NET `NativeLibrary`; compare managed/native layouts; test UTF-8, buffers, invalid versions/handles/states, create-failure output initialization, and worker-thread callbacks. Pass only on the chosen Windows x64/MSVC toolchain plus .NET harness. Header compilation alone is not a pass.
2. **M2 — Runtime/profile lifecycle:** at least 100 warmed-up load/create/stop/destroy/unload cycles; profile refcounts and handles return to baseline; no thread/resource/memory monotonic leak trend; prove shutdown ordering.
3. **M3 — Multi-session and dispatcher isolation:** two same-profile sessions, then concurrent different-profile sessions; stress concurrent API calls, callback routing, fault-range publication/retirement, and profile unload; no cross-session routing or use-after-unload.
4. **M4 — Memory primitives and OS decision:** select minimum supported Windows release; test actual `VirtualAlloc2`/`MapViewOfFile3` availability and fallback/unsupported behavior; test reserve/map/alias/protection/dirty tracking/unmap, host-region separation, and deterministic teardown.
5. **M5 — PS1 interpreter reference:** named/versioned R3000A/GTE instruction, exception, memory, and timing corpus with expected traces and provenance.
6. **M6 — CPU-only software graphics:** deterministic diagnostic frames through a CPU-owned buffer and the existing C# `HWND`; verify pixel format, width/height, pitch, resize/DPI, buffer lifetime, and operation without a GPU API/device.
7. **M7 — Audio/input:** named fixtures, defined duration/load, underrun metrics, deterministic pad events, and host-backend failure handling.
8. **M8 — First legal PS1 homebrew boot:** use owned/legal fixtures; test pacing, save-state round trip, and teardown against named corpora. Commercial-title testing, if any, uses user-supplied content and records exact title/build/config.
9. **M9 — JIT parity and performance:** compare interpreter and JIT state on the M5 corpus for SSE2 and optional AVX2. Treat 5× as a target on a named CPU-heavy benchmark, not a universal game-performance gate. FMA3 remains independently detected and guest-semantics dependent.
10. **M10 — Hardware RHI:** test each hardware feature against software reference output; distinguish swapchain out-of-date/suboptimal from device loss/removal; recover to a safe state or report failure without crashing the host.

**Phase gates:** M1–M3 are architecture/runtime sign-off. M4–M8 form the first PS1 software vertical slice. M9 validates the optional JIT path. M10 validates hardware RHI. No console hardware implementation is considered validated merely because a design document or header exists.
