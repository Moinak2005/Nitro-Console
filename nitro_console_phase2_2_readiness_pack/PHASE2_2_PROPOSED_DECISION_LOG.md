# Nitro Console — Phase 2.2 Proposed Architecture Decision Log

**Status:** Proposed decisions for owner review; not ratified and not a production specification.
**Purpose:** Resolve Phase 2.2 blockers B1–B3 and establish a controlled path to M1.

## Decision 1 — Process-lifetime native runtime owner

**Proposal:** Introduce `NitroHostRuntime.dll`, loaded once by the C# application before any console profile module. It owns the single process-wide `ProcessExceptionDispatcher`, immutable fault-range snapshot publication and reader-quiescence protocol, session-handle registry, and genuinely process-wide capability discovery.

Console profile modules (`NitroCore.PS1.dll`, `NitroCore.PS2.dll`, etc.) are plugins loaded by the runtime. They own console-specific implementation and per-session state only. They must not register/remove VEH handlers or instantiate duplicate process-wide dispatcher singletons.

**Lifetime:** Load runtime → resolve host ABI → load profile plugin → create session(s) → stop/destroy all sessions → unload profile plugins after their last session → shut down dispatcher and quiesce readers → unload runtime.

**M1 implication:** The public `nitro_core_abi.h` exports belong to `NitroHostRuntime.dll`. The profile plugin boundary is a separate internal, versioned C ABI or a versioned function table supplied by the runtime; do not make each profile DLL carry a separate copy of the public host API.

## Decision 2 — Session concurrency and profile loading

**Proposal:** The native runtime supports multiple independent sessions for isolation testing. Multiple sessions using the same profile share one loaded profile module but receive independent session instances. Different profile modules may be loaded at the same time when different sessions require them; each module is unloaded only after its final session is destroyed and all calls into it have quiesced.

The v1 C# product UI may still enforce one active gameplay session if that is the desired user experience. This UI restriction does not weaken native M2/M3 concurrency tests.

**M3 minimum:** Two concurrent sessions of the same stub profile; then a cross-profile load/unload test with two different stub profiles before claiming cross-profile isolation.

## Decision 3 — Session handle model

**Proposal:** Use the draft's `uint64_t NitroSessionHandle` token, with zero reserved as invalid. The runtime registry validates tokens before accessing a session. Tokens must not be raw pointers. Use a monotonically allocated or index-plus-generation scheme with defined wrap handling so stale handles cannot accidentally address a newly created session.

## Decision 4 — ABI version representation

**Proposal:** Keep the draft's packed `uint32_t` version for ABI v1: high 16 bits = major, low 16 bits = minor. `Nitro_GetAbiVersion()` returns that value. Major mismatch is fatal; a higher minor is accepted only under documented append-only compatibility and feature checks. Revisit a larger `NitroAbiInfo` structure only when capability negotiation needs fields that cannot be represented by version plus explicit feature exports.

## Decision 5 — Destroy contract

**Proposal:** `Nitro_DestroySession` returns `NitroResult`. Success guarantees that the handle is invalid, all session workers are joined, callbacks and fault readers are quiescent, profile code can no longer be entered for that session, and session-owned resources are released. If teardown cannot establish those guarantees, return an error and keep the owning profile module/runtime loaded; never report successful destruction and then unload potentially executing code.

Repeated destroy of an already-invalid token returns `NITRO_ERROR_INVALID_HANDLE` (unless the project deliberately chooses idempotent success; select one behavior and test it consistently).

## Decision 6 — Callback model

**Proposal:** Keep log, performance, runtime-error, and state-changed callbacks. Callbacks may originate on native worker threads, run without internal locks held, and receive UTF-8 strings valid only for the callback duration. The host roots callback delegates and `user_data` until destroy completes. Callbacks enqueue UI work; they never synchronously wait on the UI dispatcher. No callback may occur after `Stop` returns; no callback or profile callback code may occur after `Destroy` returns.

The host must enqueue stop/destroy requests initiated by a callback and execute them only after returning from the callback.

## Decision 7 — API concurrency

**Proposal:**
- `GetAbiVersion`: thread-safe and stateless.
- `ProbeTitleMetadata`: thread-safe, stateless, no session or hardware initialization.
- `GetLastError`: thread-local error record for the calling native thread; document session-specific versus null-session behavior.
- `ResizeViewport`, `PushInputState`, and runtime settings: validate arguments, then enqueue ordered session commands; return a defined queue/acceptance result.
- `SaveState` and `LoadState`: serialized session operations; define whether they block or enqueue and how completion is reported.
- `Start`, `Pause`, `Stop`, and `Destroy`: serialized through the session state machine. `Destroy` cannot race any other API call using that handle.
- Never hold the global handle-registry lock while executing profile code or invoking callbacks.

## Decision 8 — Minimum Windows version and memory APIs

**Proposal:** Select and document a single minimum supported Windows release for v1. At startup, detect availability of `VirtualAlloc2` and `MapViewOfFile3`; use a separately tested fallback for supported configurations or return a clear unsupported capability. Do not infer support from the OS name alone. Record the exact API availability checks and test environment in M4.

**Owner action required:** Confirm whether v1 supports Windows 10 or is Windows 11-only. Do not silently assume a minimum OS version.

## Decision 9 — CPU-only graphics output

**Proposal:** `SoftwareFramePresenter` consumes a CPU-owned framebuffer with explicit pixel format, width, height, pitch, and buffer-lifetime contract. Rendering that frame must not require Vulkan, D3D12, a shader, or a GPU upload. The host provides a separate CPU presentation path for bring-up and GPU-device-loss scenarios; GPU upload is an optional fast path. A Windows GDI/DIB presentation implementation is a reasonable first M6 candidate, subject to a small prototype.

## Decision 10 — Test fixtures and provenance

**Proposal:** Add `NitroConsole_TestManifest.md` before M5–M10. Each fixture records: stable ID, filename or generation recipe, SHA-256, source/provenance URL or author, license/redistribution status, expected state/frame/audio output, runner command, platform requirements, and exact pass tolerance. Prefer generated deterministic diagnostic patterns and original test ROM/homebrew written for Nitro. Do not commit proprietary firmware, keys, BIOS, game data, or unclear-license binaries.

## M1 implementation order

1. Ratify Decisions 1–7 for the ABI/runtime boundary. Record Decision 8's minimum OS target before implementing memory APIs.
2. Copy the ratified ABI header to one canonical path, e.g. `include/nitro/nitro_core_abi.h`; do not maintain a second competing “draft” header as normative.
3. Add native C and C++ compile-only translation units that include the exact same header.
4. Add `static_assert(sizeof(...))` and `static_assert(offsetof(...))` for every public struct, plus a native function that reports the layout table to the C# harness.
5. Build the empty `NitroHostRuntime.dll` stub with every public export and inspect `dumpbin /exports` output.
6. Build a C# console/test project that loads the DLL with `NativeLibrary.Load`, resolves every export, and compares `Marshal.SizeOf`/`Marshal.OffsetOf` against native values.
7. Test non-default structure round trips, UTF-8, 0/1/exact/short buffers, callbacks from a native worker thread, invalid version, undersized structures, invalid handles, invalid state transitions, missing DLL/export, and create-failure output-handle initialization.
8. M1 passes only when all tests pass on the chosen Windows x64/MSVC toolchain. A header that merely compiles is not an M1 pass.

## Non-goals for M1

No guest CPU, GPU, MMU, DMA, BIOS/firmware, game loader, audio emulation, JIT, fastmem/VEH ranges, or console hardware implementation. M1 proves only the native/managed ABI and host runtime loading boundary.

## Required follow-up document edits after decisions are ratified

- 02 and 04: define runtime owner and dispatcher lifetime.
- 06 and 07: define module/session loading semantics and concurrency.
- 07: replace the legacy illustrative declarations with the one normative header and exact per-export contracts.
- 01, 03, 06, 09: remove or mark historical every stale AVX2-only reference.
- 05 and 06: correct presenter and fallback guarantees.
- 03 and 04: separate guest memory semantics from host allocation/granularity claims and attach evidence.
- 06: add firmware/boot evidence ledger.
- 08: include interpreter/JIT/WHPX/MSHV comparison and dependency bill of materials status.
- 09: make M1–M10 the single authoritative roadmap and separate architecture sign-off (M1–M3) from PS1 software vertical slice (M4–M8).

**Approval rule:** These are proposals only. Do not overwrite baseline documents or begin profile implementation until the owner has reviewed and ratified the decisions. After ratification, make one controlled Phase 2.2 correction commit and review the complete nine-document diff.
