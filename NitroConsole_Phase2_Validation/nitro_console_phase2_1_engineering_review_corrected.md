# Nitro Console — Phase 2.1 Engineering Review (Corrected)

**Document status:** Corrected engineering review / authoritative Phase 2.1 delta; pre-implementation  
**Baseline reviewed:** Phase 2 documents 01–09  
**Review date:** 2026-12-20  
**Baseline treatment:** Document 09 remains an architectural baseline, not a frozen production specification. This corrected review supersedes the earlier Phase 2.1 draft where the two differ. The nine baseline documents have not yet been edited.

## 0. Executive disposition

The original Phase 2.1 review correctly identified the major cross-document risks: process-wide VEH handling, missing host-ISA fallback rules, RHI naming drift, incomplete C ABI definitions, an oversized Phase 3A milestone, weak evidence traceability, and premature “final approved” status.

This correction pass makes the proposed solutions more precise and corrects several upstream citations. The most material source-audit correction is that the cited xemu commit **does contain a real QEMU WHPX backend** under `target/i386/whpx/`; the earlier inference from the absence of `accel/whpx/` was incomplete.

**Recommendation:** Integrate this corrected review into the nine baseline documents, then freeze v2.1 only after the ABI proof and session-isolation gates pass. Do not begin full console hardware implementation before those gates.

### Review method and limits

- The 24 original evidence-matrix file/symbol references were checked at their exact pinned upstream commits across all eight repositories.
- Additional definition/build files were fetched to resolve forward declarations, type definitions, and conditional WHPX build wiring.
- The source audit verified repository paths, commit-pinned file contents, and cited symbols. It did not build or run the upstream emulators, independently reproduce all REA reports, or prove NitroCore behavior.
- The REA execution engine was not available among the connected tools in this session. This is an independent source-symbol verification, not a claimed REA re-run.
- Upstream source existence is evidence for an implementation pattern, not proof that Nitro’s adaptation is correct, performant, cycle-accurate, or legally reusable.

---

## 1. Cross-document findings and required resolutions

| # | Documents | Finding | Corrected resolution |
|---|---|---|---|
| 1 | 02, 04 | A single active-session pointer in the VEH trampoline is unsafe for concurrent sessions and unload. | Use one process-lifetime dispatcher and an immutable RCU/epoch-published range table. Unregister by publishing a snapshot without the session’s ranges and waiting for all readers that could hold the old snapshot to quiesce. |
| 2 | 03, 05, 06, 09 | AVX2/FMA3 is assumed without a runtime-checked x86-64 baseline. | Define three execution levels: interpreter/scalar reference, mandatory x86-64 SSE2, and optional AVX2. Detect FMA3, BMI1/2, and other extensions independently; do not bundle them into one assumed tier. |
| 3 | 02, 05, 06, 08, 09 | Presenter and capability naming differs; API fallbacks, device loss, and accuracy policy are underspecified. | Standardize on `SoftwareFramePresenter` and `GfxCapabilities::supports_*`. Specify per-console semantic fallback tiers, swapchain/device recovery, and accuracy tests. |
| 4 | 07 | The ABI uses C `bool` and platform-dependent types, references undefined structures, and lacks complete lifecycle/versioning rules. | Adopt the fixed-width, versioned ABI contract in Section 2D below. |
| 5 | 09 | Phase 3A combines too many subsystems into one gate. | Replace it with ten independently testable milestones M1–M10 in Section 2E. |
| 6 | 01, 08 | Evidence labels do not distinguish upstream existence from Nitro validation. | Use the seven-column matrix in Section 3: Decision plus six explicit traceability fields. |
| 7 | 09 | “Final Approved” overstates readiness before the engineering review and integration gates. | Rename document 09 to “Architectural Baseline (v2.1 Pre-Implementation)”. Freeze only after Phase 2.1 integration and M1–M3 pass. |

---

## 2. Corrected engineering resolutions

### 2A. Process-level session isolation and Windows VEH

Windows vectored exception handlers registered through `AddVectoredExceptionHandler` are process-wide. A console profile DLL must not independently install or remove a handler. One persistent `NitroHostRuntime` owns the `ProcessExceptionDispatcher`.

#### Required architecture

1. **One persistent dispatcher.** Install the VEH once for the host process. Keep the dispatcher and its handler code loaded while any session can register fault ranges.
2. **Immutable range snapshots.** Store entries such as `session_id`, `base`, `end`, callback, and context in an immutable table snapshot. Publish snapshots atomically. The VEH read path must not take an `SRWLOCK`, allocate memory, wait on a condition variable, call managed code, or allow C++ exceptions to escape.
3. **Proven reader-lifetime protocol.** Use a reviewed RCU/epoch or hazard-pointer implementation. A reader must enter its read-side critical section before loading the published snapshot. A writer serializes registrations, builds a replacement snapshot, atomically publishes it, then waits for every reader that could still hold the previous snapshot to leave before reclaiming that snapshot or releasing any callback context it references.
4. **No per-entry counter race.** A stand-alone `active_calls` counter is insufficient unless entry acquisition and the `ACTIVE`-to-`RETIRING` transition are proven atomic as one lifetime protocol. The implementation must prove that a handler cannot observe an entry, pause before acquiring its reference, and resume after the entry has been reclaimed or reused.
5. **Safe range routing.** Session virtual ranges must not overlap unless the dispatcher explicitly defines deterministic routing. Faults outside registered ranges, unsupported exception codes, and faults not handled by the callback return `EXCEPTION_CONTINUE_SEARCH`.
6. **Minimal handler contract.** Fault callbacks are native, `noexcept`, bounded, and exception-context-safe. They must not invoke C# delegates, acquire arbitrary locks, perform I/O, or allocate.
7. **Complete module-unload barrier.** VEH quiescence alone is not sufficient to unload a profile DLL. `Nitro_DestroySession` must stop and join every profile worker, prevent new exported API calls, wait for all in-flight native calls and fault callbacks, release the session’s range registrations, and guarantee that no callback or instruction pointer can still enter the profile module before C# calls `NativeLibrary.Free`.
8. **Dispatcher lifetime.** The process-level handler itself is removed only during host-runtime shutdown after all sessions are gone and all handler readers have quiesced.

#### Acceptance criteria

- Run two simultaneous test sessions with non-overlapping registered fault ranges and at least eight faulting worker threads.
- Repeatedly register, unregister, stop, destroy, and unload one session while the other continues running.
- Run at least 100 lifecycle iterations under stress.
- Pass with zero cross-session dispatches, use-after-free reports, access violations attributable to teardown, deadlocks, leaked handlers, callbacks after `Destroy` returns, or worker threads surviving `Stop`.
- Include a deterministic test that races a handler’s snapshot acquisition against unregistration and snapshot reclamation. A test that only exercises sequential register/unregister is insufficient.

### 2B. Host CPU compatibility and executable memory

The earlier text called this a four-tier contract but listed only three tiers. The corrected design defines **three execution levels**. Optional ISA extensions are independent capabilities, not separate mandatory tiers.

#### `HostCpuCapabilities`

Detect the maximum supported CPUID leaf before querying feature leaves. Query the relevant standard and extended leaves. Execute `XGETBV` only after confirming OSXSAVE support. AVX-family code generation is permitted only when the CPU advertises the feature and the OS has enabled the required extended register state.

At minimum, record:

- x86-64 baseline: SSE2.
- Optional SIMD: SSSE3, SSE4.1, SSE4.2, AVX, AVX2.
- Optional arithmetic: FMA3.
- Optional bit-manipulation: BMI1, BMI2, POPCNT, MOVBE.

For AVX/AVX2, verify OSXSAVE and the required XCR0 XMM/YMM state bits before dispatching to those paths. Check AVX2 through the appropriate CPUID leaf. Check FMA3 separately. Do not infer FMA3 or BMI2 merely because AVX2 is present.

#### Three execution levels

1. **Reference:** portable C++ scalar implementation and guest interpreter. This is the correctness oracle and diagnostic fallback.
2. **Baseline native:** x86-64 SSE2 implementation. SSE2 is the x86-64 baseline and must not depend on AVX, FMA3, or BMI extensions.
3. **Optimized native:** AVX2 kernels or emitters when AVX2 and OS state support are present. FMA3 and BMI1/2 instructions may be emitted only where individually detected and where their semantics are valid.

A forced test option such as `cpu-tier=avx2` must fail clearly or report the test as unsupported on a host without that capability. It must never execute an illegal instruction as a fallback strategy.

#### Floating-point parity

FMA contraction can change rounding compared with separate multiply and add operations. JIT parity therefore cannot be asserted merely because two paths use the same guest instruction decoder.

- Define the guest-visible precision, rounding, NaN, denormal, and saturation rules for each CPU profile.
- Disable contraction where it changes guest-visible results, or implement an explicitly tested equivalent.
- Require bit-identical results for integer/state behavior and for floating-point test cases whose guest semantics demand exact bit patterns. Use per-instruction documented tolerances only where the guest hardware itself permits them.
- Compare every JIT tier against the interpreter on a named, reproducible test corpus.

#### W^X code-cache contract

- Default allocation: `PAGE_READWRITE` while emitting code, then `PAGE_EXECUTE_READ` before execution.
- Flush the instruction cache after code emission or patching.
- Do not leave a page simultaneously writable and executable.
- Dual-mapped RW/RX views may be evaluated as an optional optimization, but they are not the default strict W^X guarantee: the same physical backing is writable through one alias and executable through another. Validate this against the threat model, process mitigations, and code-cache design before enabling it.
- For code patching, stop or safely synchronize executing threads, switch permissions as needed, patch, flush, and return the page to executable/read-only state.
- Invalidation uses generation/epoch or equivalent tracking; jump-table links are invalidated atomically, and code pages are reclaimed only after no execution thread can still be inside them.

#### Acceptance criteria

- Run reference, SSE2, and AVX2 paths on the same CPU test corpus.
- Compare architectural register state, memory effects, exceptions, and cycle/event ordering. Check floating-point bit patterns according to the guest-specific rules above.
- Test runtime feature detection with mocked CPUID/XCR0 combinations, including AVX advertised without usable OS YMM state.
- Test invalidation while other emulation threads are executing compiled blocks.
- Measure JIT speedup on a named benchmark set. Do not promise a universal speedup across every game or instruction mix.

### 2C. Graphics RHI, fallback, recovery, and accuracy

Standard names:

- Presenter: **`SoftwareFramePresenter`**.
- Capability fields: **`GfxCapabilities::supports_*`**.
- Keep API-specific capability discovery separate; Vulkan and D3D12 do not expose identical feature sets.

#### Seven required contracts

| Contract | Required behavior |
|---|---|
| Capability negotiation | Query Vulkan feature structures/extensions and D3D12 feature support at device initialization. Store an immutable capability manifest. Do not assume that a Vulkan feature implies a matching D3D12 feature, or vice versa. |
| Shader lowering | Lower only when guest semantics are preserved. FP16-to-FP32 emulation must preserve the guest’s required rounding and conversion points. INT64 must use native 64-bit operations or a correct pair-of-32-bit/software implementation; replacing INT64 with INT32 is not a valid general fallback. |
| Ordered fragment operations | Use Vulkan fragment-shader interlock or D3D12 ROV only after exact capability and driver checks. Multi-pass barriers or native render-target paths are fallbacks only when the console-specific implementation proves equivalent ordering, blending, depth, and feedback semantics. Otherwise use the console’s software renderer. |
| Software output | `SoftwareFramePresenter` produces a CPU-owned frame buffer with explicit format, pitch, dimensions, and lifetime. Uploading that buffer through a GPU swapchain is an optional presentation path, not a device-independent fallback. Provide a host-side CPU presentation route for bring-up and device-loss scenarios. |
| Device-loss recovery | Treat `VK_ERROR_OUT_OF_DATE_KHR` and `VK_SUBOPTIMAL_KHR` as swapchain-recreation conditions, not automatically as device loss. Treat `VK_ERROR_DEVICE_LOST` separately. For D3D12, detect device removal/reset and record `GetDeviceRemovedReason`. Stop submissions, quiesce workers, recreate device-dependent objects, restore resources/caches, and resume only after successful recovery. |
| Driver workarounds | Key workarounds by graphics API, vendor ID, device ID, driver version, and any required OS/adapter revision. A D3D12 LUID identifies an adapter; it is not a driver version. Log each applied workaround and allow it to be disabled for diagnosis. |
| Rendering accuracy tests | Use deterministic console-specific inputs and reference frames. Require exact comparison for the software reference. For hardware paths, define per-test pixel/channel/depth tolerances and mismatch limits. PSNR/SSIM may be supplemental metrics but must not replace feature-specific checks for blending, depth, dithering, masks, and alpha testing. |

#### Renderer support tiers

Each console renderer reports its selected mode and why:

- **Validated hardware path:** passes that profile’s required semantic tests on the selected API/driver.
- **Validated alternate hardware path:** a second path with the same required test coverage.
- **Software path:** correctness-first CPU implementation.
- **Unsupported:** no path is known to preserve the required guest behavior. Do not silently downgrade to a visually plausible but semantically incorrect mode.

A `SoftwareFramePresenter` that uploads through a lost GPU device is not a device-loss recovery mechanism. The CPU framebuffer and the host presentation method must remain usable independently of the failed device.

### 2D. Formal C ABI v1 contract

The ABI must be C-compatible, fixed-width for scalar fields, versioned, and explicit about Windows x64 calling convention and structure layout. Raw C `bool`, plain `int`, `long`, C++ types, C++ exceptions, `std::string`, references, and compiler-dependent enum return types are prohibited across the ABI.

#### Required ABI definitions

The ABI header must define:

- `NitroResult` as `int32_t`, with named result constants expressed as macros or constants. Do **not** use a C enum as ABI storage or return type.
- Scalar fields using `uint8_t`, `uint32_t`, `uint64_t`, `int32_t`, or `float`. Pointer and callback fields remain ordinary C ABI pointers. The supported target is explicitly Windows x64.
- `NITRO_CALL` as `__cdecl` on Windows and `NITRO_API` export/import macros. Use `extern "C"`, verify undecorated export names, and maintain a stable export list.
- Pack-8 structure layout. Add native `static_assert` checks for `sizeof` and `offsetof`, with corresponding C# `Marshal.SizeOf` and `Marshal.OffsetOf` tests. Document the supported compiler and architecture.
- The full structures: `NitroSessionConfig`, `NitroViewportInfo`, `NitroTitleInfo`, `NitroPadState`, and `NitroHostCallbacks`.
- The full export surface: ABI version, last-error retrieval, metadata probe, session create/load/start/pause/stop/destroy, viewport resize, input state, runtime setting, save state, and load state.

Every exported structure begins with `uint32_t struct_size` and `uint32_t abi_version`.

#### Mandatory operational rules

1. **Structure sizing:** Do not require `struct_size` to equal the current `sizeof`. Reject structures smaller than the required v1 prefix; accept larger structures by reading/writing only fields known to the current DLL. Structures are append-only within an ABI major version. Optional fields absent from a shorter structure receive documented defaults. For output structures, never write beyond the caller-provided size.
2. **Versioning:** Reject an incompatible major version. Negotiate minor-version features through the version value and documented export availability. The host must not call an export or use a field that the loaded DLL does not advertise.
3. **Enums:** ABI fields and return values use fixed-width integer types. Keep symbolic constants as macros/constants; do not expose C enums as ABI storage or return types.
4. **Strings:** All strings are UTF-8 and NUL-terminated. Input string pointers are borrowed only for the duration of the call; native code copies anything it needs beyond return. Output text is written into caller-owned buffers. `Nitro_GetLastError` returns an API status, writes a numeric error through an output parameter, reports required message bytes, and NUL-terminates whenever capacity is nonzero. A NULL session reads the calling thread’s last create/probe error.
5. **Callbacks:** Callback function pointers and `user_data` remain valid until `DestroySession` returns. Callbacks may originate on native worker threads. Native code invokes callbacks without holding internal locks and catches all native exceptions. Managed reverse-P/Invoke callbacks catch all managed exceptions and enqueue UI work; they do not synchronously wait on the UI dispatcher.
6. **Reentrancy:** The host must not synchronously call `Stop` or `Destroy` from inside a native callback. A callback may enqueue a host command; the host executes it after returning from the callback. This avoids a worker attempting to join itself.
7. **Lifecycle:** `Stop` transitions to STOPPING, prevents new work, signals all workers, and joins all session worker threads before returning STOPPED. No callbacks occur after `Stop` returns. `Destroy` calls `Stop` if necessary, unregisters VEH ranges, waits for dispatch and API-call quiescence, releases session resources, and guarantees no callback or code path remains inside the profile DLL after it returns.
8. **API concurrency:** Define thread-safe calls individually. `ResizeViewport`, `PushInputState`, and runtime-setting changes may be queued thread-safe commands. `Stop` and `Destroy` are serialized by the host wrapper; `Destroy` must not race another exported call using the same handle.
9. **Failure handling:** `Nitro_CreateSession` sets `out_session` to NULL before work begins. Every exported function catches all C++ exceptions and translates failures to `NitroResult`. The DLL never lets C++ exceptions cross the ABI. If DLL load or export resolution fails, C# reports a host-side error; `Nitro_GetLastError` cannot be called when the DLL never loaded.
10. **Pointer contract:** Null and structure-size validation is mandatory. Arbitrary invalid pointers cannot be made safe by the ABI; callers must provide valid readable/writable memory for the documented duration.
11. **Pause:** `Nitro_Pause` takes `uint32_t paused`, where zero means resume and one means pause.
12. **Export stability:** Use `extern "C"`, `NITRO_CALL`, `NITRO_API`, and a stable `.def`/export list where needed. Confirm undecorated export names in a test build.

### 2E. Decomposed Phase 3A milestones M1–M10

| Milestone | Scope | Pass/fail acceptance criteria |
|---|---|---|
| **M1 — ABI PoC** | `nitro_core_abi.h`, a minimal `NitroCore.Stub.dll`, and the C# `NativeLibrary` wrapper. | Load and resolve every required export; compare native and C# sizes/offsets; check ABI major/minor; round-trip config, title, pad, and viewport structures; receive callbacks; test UTF-8 and error-buffer truncation; reject short structures and incompatible major versions. Test arbitrary invalid pointers only in an isolated crash/fuzz process, not the normal unit-test process. |
| **M2 — DLL Load/Unload Stress** | Repeated dynamic load/create/stop/destroy/unload and error paths. | At least 100 cycles after a warm-up period. Process handle and thread counts return to baseline after each batch. Private bytes show no monotonic growth and remain within a documented allocator/runtime tolerance. Missing DLL, missing export, incompatible ABI, and initialization failures leave the host responsive. |
| **M3 — Session and VEH Isolation** | `ConsoleSession` lifecycle, `ProcessExceptionDispatcher`, native `EmuThread` state machine. | Two concurrent sessions pass fault-routing, pause, stop, and destroy tests. Unloading A never invokes A code or callbacks and never disrupts B. RCU/epoch race test passes. No callbacks fire after `Destroy` returns. |
| **M4 — Memory Primitives** | `SharedMemorySection`, `VirtualAddressSpace`, MMIO primitives, endian wrappers. | Unit tests cover aliasing, mirror behavior, read/write protections, dirty tracking, and deterministic unmap. Optional newer Windows APIs must have a documented minimum OS version and a tested fallback or a clear unsupported result. |
| **M5 — PS1 Interpreter** | R3000A interpreter, scheduler, firmware/content loader. | Pass a named, versioned CPU/GTE instruction and exception test corpus. Preserve expected register, memory, exception, and timing traces. Publish exact test fixtures and their provenance. |
| **M6 — Software Graphics Output** | PS1 software GPU and `SoftwareFramePresenter` through the existing C# viewport. | Render deterministic generated diagnostic frames and homebrew test patterns with correct format, pitch, resize, and DPI handling. Do not make a proprietary BIOS logo a required milestone. Confirm the CPU frame path works without compiling a GPU shader. |
| **M7 — Audio and Input** | Audio ring buffer/WASAPI or Null backend, PS1 SPU, pad input. | A named audio fixture produces the expected 44.1 kHz output; underruns are zero under a defined test load and measured duration. Input tests drive a homebrew diagnostic app or test menu with reproducible controller events. |
| **M8 — First PS1 Boot and Game Execution** | CD-ROM controller, DMA, disc formats, firmware/user content path, save-state integration. | First pass uses legal homebrew fixtures. Any commercial-title test uses user-supplied content and records exact title/build/configuration. Require repeatable frame pacing, save-state round-trip, and clean teardown on the named test set; do not imply compatibility with all titles. |
| **M9 — JIT IR and HostCpuCapabilities** | Linear IR, SSE2 baseline emitter, optional AVX2 path, W^X code cache. | Compare architectural state with the M5 interpreter across the same corpus. Run on SSE2 and AVX2-capable hosts or use documented capability simulation for dispatch tests. A 5× median speedup may be retained as a target on a named CPU-heavy microbenchmark, not a universal pass condition for every game. Correctness takes priority. |
| **M10 — Hardware Graphics RHI** | Vulkan/D3D12 RHI, PS1 hardware renderer, device/swapchain recovery. | Run the per-feature hardware-vs-software accuracy suite. Simulate swapchain-out-of-date separately from device loss. Device removal recovery either succeeds or leaves the session in a reported, safe software/failed state without crashing the C# host. |

---

## 3. Independent upstream source-symbol verification

The matrix retains the original decision/claim column plus the six requested traceability fields; therefore it has **seven displayed columns**. Every source link is pinned to the exact commit cited in the prior matrix.

| Decision / claim | Source evidence | Source commit | Source file and symbol | Nitro adaptation | Validation test | Audit status |
|---|---|---|---|---|---|---|
| EmuThread and SwitchableSetting patterns | Lichii contains an `EmuThread` implementation and a `SwitchableSetting` template. | Lichii `2dada099e81b03c0686a6c0da1da1135a43d3d1b` | [emu_thread.h — class EmuThread](https://github.com/zortos293/Lichii/blob/2dada099e81b03c0686a6c0da1da1135a43d3d1b/src/qt_common/render/emu_thread.h); [settings_setting.h — class SwitchableSetting](https://github.com/zortos293/Lichii/blob/2dada099e81b03c0686a6c0da1da1135a43d3d1b/src/common/settings_setting.h). `bootmanager.h` only forward-declares `EmuThread`; it is not the class definition. | Adapt the separation into the existing C# host and native `ConsoleSession`/`EmuThread`. | M1–M3 ABI, thread lifecycle, and config restoration tests. | SOURCE_SYMBOLS_VERIFIED; NITRO_VALIDATION_PENDING |
| Per-system state ownership | Dolphin defines `Core::System` as the class encapsulating the running system. | Dolphin `2a1bcd932f370a4f315ea4599426a4bc6c4a5661` | [System.h — class System](https://github.com/dolphin-emu/dolphin/blob/2a1bcd932f370a4f315ea4599426a4bc6c4a5661/Source/Core/Core/System.h). | Use a `ConsoleSession` ownership root; do not assume Dolphin’s exact lifetime model can be copied unchanged. | M2–M3 multi-session and leak tests. | SOURCE_SYMBOL_VERIFIED; NITRO_VALIDATION_PENDING |
| PS1 scheduler, software GPU, and x64 recompiler | DuckStation defines `TimingEvent`, `GPU_SW`, and `X64Recompiler` in the cited headers. | DuckStation `db9e9802afde5bc69f81d604e4974e4b25055d81` | [timing_event.h — TimingEvent](https://github.com/stenzek/duckstation/blob/db9e9802afde5bc69f81d604e4974e4b25055d81/src/core/timing_event.h); [gpu_sw.h — GPU_SW](https://github.com/stenzek/duckstation/blob/db9e9802afde5bc69f81d604e4974e4b25055d81/src/core/gpu_sw.h); [cpu_recompiler_x64.h — X64Recompiler](https://github.com/stenzek/duckstation/blob/db9e9802afde5bc69f81d604e4974e4b25055d81/src/core/cpu_recompiler_x64.h). | Clean-room scheduler, software renderer, and optional Nitro JIT layers. | M5–M10 CPU/GTE tests, frame output, and JIT/interpreter parity. | SOURCE_SYMBOLS_VERIFIED; NITRO_VALIDATION_PENDING |
| PS2 microVU, MTGS, and software GS | PCSX2 defines `microVU` and `GSRendererSW`. `MTGS.h` exposes a namespace/module with thread-management functions; it is not an MTGS class definition. | PCSX2 `65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b` | [microVU.h — struct microVU](https://github.com/PCSX2/pcsx2/blob/65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b/pcsx2/x86/microVU.h); [MTGS.h — namespace MTGS, StartThread, ShutdownThread, GetThreadHandle](https://github.com/PCSX2/pcsx2/blob/65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b/pcsx2/MTGS.h); [GSRendererSW.h — class GSRendererSW](https://github.com/PCSX2/pcsx2/blob/65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b/pcsx2/GS/Renderers/SW/GSRendererSW.h). | Keep microVU specialized; use explicit graphics/worker-thread contracts; build an independent software GS. | Phase 3B VU accuracy, GS blending/DATE, and worker synchronization tests. | SOURCE_SYMBOLS_VERIFIED; NITRO_VALIDATION_PENDING |
| PS3 PPU/SPU and reservations | RPCS3 defines `PPUTranslator` and `spu_recompiler_base`. `vm_reservation.h` defines `reservation_acquire` and uses 128-byte alignment logic. | RPCS3 `ffbb3493f8d33e1fbabec40182d5292a3cdc69ef` | [PPUTranslator.h — PPUTranslator](https://github.com/RPCS3/rpcs3/blob/ffbb3493f8d33e1fbabec40182d5292a3cdc69ef/rpcs3/Emu/Cell/PPUTranslator.h); [SPURecompiler.h — spu_recompiler_base](https://github.com/RPCS3/rpcs3/blob/ffbb3493f8d33e1fbabec40182d5292a3cdc69ef/rpcs3/Emu/Cell/SPURecompiler.h); [vm_reservation.h — reservation_acquire](https://github.com/RPCS3/rpcs3/blob/ffbb3493f8d33e1fbabec40182d5292a3cdc69ef/rpcs3/Emu/Memory/vm_reservation.h). | Keep PPU and SPU pipelines independent; make Nitro’s exclusive-monitor framework configurable and profile-specific. | Phase 3D reservation, SPU event, and PPU/SPU synchronization tests. | SOURCE_SYMBOLS_VERIFIED; NITRO_VALIDATION_PENDING |
| PSP IR, graphics abstraction, and HLE | PPSSPP defines `IRInst`, `DrawContext`, and `HLEFunction`. `IRInterpreter.h` only forward-declares `IRInst`; the definition is in `IRInst.h`. | PPSSPP `50d1ddced94712bf6d2819c9be2a027bdb86a6c2` | [IRInst.h — struct IRInst](https://github.com/hrydgard/ppsspp/blob/50d1ddced94712bf6d2819c9be2a027bdb86a6c2/Core/MIPS/IR/IRInst.h); [thin3d.h — class DrawContext](https://github.com/hrydgard/ppsspp/blob/50d1ddced94712bf6d2819c9be2a027bdb86a6c2/Common/GPU/thin3d.h); [HLE.h — struct HLEFunction](https://github.com/hrydgard/ppsspp/blob/50d1ddced94712bf6d2819c9be2a027bdb86a6c2/Core/HLE/HLE.h). | Adapt the linear IR, thin graphics abstraction, and HLE boundary as patterns only. | Phase 3B Allegrex/VFPU, GE, and HLE test suites. | SOURCE_SYMBOLS_VERIFIED; NITRO_VALIDATION_PENDING |
| GC/Wii UberShader helpers and PPC JIT | Dolphin’s `UberShaderCommon.h` declares the `UberShader` namespace; `Jit.h` defines `Jit64`. The small header alone does not prove the full shader-stutter mitigation claim. | Dolphin `2a1bcd932f370a4f315ea4599426a4bc6c4a5661` | [UberShaderCommon.h — namespace UberShader](https://github.com/dolphin-emu/dolphin/blob/2a1bcd932f370a4f315ea4599426a4bc6c4a5661/Source/Core/VideoCommon/UberShaderCommon.h); [Jit.h — class Jit64](https://github.com/dolphin-emu/dolphin/blob/2a1bcd932f370a4f315ea4599426a4bc6c4a5661/Source/Core/Core/PowerPC/Jit64/Jit.h). | Use shader helpers and hybrid compilation only where Nitro’s own GX/TEV tests justify them. | Phase 3C TEV accuracy and compilation-stutter benchmarks. | SYMBOLS_VERIFIED; CLAIM_NARROWED; NITRO_VALIDATION_PENDING |
| Original Xbox WHPX and NV2A | The pinned xemu commit contains a real QEMU WHPX backend under `target/i386/whpx`. `accel/meson.build` is not the complete location for architecture-specific accelerator code. `NV2AState` is defined in `nv2a_int.h` and used by `nv2a.c`. | xemu `fdffc507c77e8bb41431798aef0e628ce23bfa1f` | [target/i386/meson.build](https://github.com/xemu-project/xemu/blob/fdffc507c77e8bb41431798aef0e628ce23bfa1f/target/i386/meson.build); [target/i386/whpx/meson.build](https://github.com/xemu-project/xemu/blob/fdffc507c77e8bb41431798aef0e628ce23bfa1f/target/i386/whpx/meson.build); [whpx-all.c](https://github.com/xemu-project/xemu/blob/fdffc507c77e8bb41431798aef0e628ce23bfa1f/target/i386/whpx/whpx-all.c); [nv2a_int.h — NV2AState](https://github.com/xemu-project/xemu/blob/fdffc507c77e8bb41431798aef0e628ce23bfa1f/hw/xbox/nv2a/nv2a_int.h). | Keep WHPX as a real candidate, not an assumed solution. Compare it with MSHV, an x86 interpreter, and an x86-32-to-x86-64 JIT for Nitro’s device/MMIO model. | Original Xbox spike: build/configuration, boot, VM-exit/MMIO behavior, correctness, compatibility, and frame-time benchmark. | SOURCE_SYMBOLS_VERIFIED; PRIOR INFERENCE CORRECTED; NITRO SPIKE REQUIRED |
| Xbox 360 HIR and shader translators | Xenia defines `HIRBuilder`, `DxbcShaderTranslator`, and `SpirvShaderTranslator`. | Xenia `95a5c3ee250f80c3b9d139658649d9ffb6db3eec` | [hir_builder.h — HIRBuilder](https://github.com/xenia-project/xenia/blob/95a5c3ee250f80c3b9d139658649d9ffb6db3eec/src/xenia/cpu/hir/hir_builder.h); [dxbc_shader_translator.h — DxbcShaderTranslator](https://github.com/xenia-project/xenia/blob/95a5c3ee250f80c3b9d139658649d9ffb6db3eec/src/xenia/gpu/dxbc_shader_translator.h); [spirv_shader_translator.h — SpirvShaderTranslator](https://github.com/xenia-project/xenia/blob/95a5c3ee250f80c3b9d139658649d9ffb6db3eec/src/xenia/gpu/spirv_shader_translator.h). | Build Nitro HIR and shader paths independently; prove EDRAM semantics and fallback correctness. | Phase 3C/3D translator parity and ROV/interlock/native-render-target tests. | SOURCE_SYMBOLS_VERIFIED; NITRO_VALIDATION_PENDING |
| Switch 1 versus Switch 2 separation | Lichii’s `hardware_properties.h` says Switch 1 applications use cores 0–3, Switch 2 applications can request 0–5, and `NUM_CPU_CORES` is set to 6. `macro_turing_jit.h` identifies the Turing MME target as TU104/GA10x. | Lichii `2dada099e81b03c0686a6c0da1da1135a43d3d1b` | [hardware_properties.h — NUM_CPU_CORES and application core comments](https://github.com/zortos293/Lichii/blob/2dada099e81b03c0686a6c0da1da1135a43d3d1b/src/core/hardware_properties.h); [macro_turing_jit.h — TuringMacroJit](https://github.com/zortos293/Lichii/blob/2dada099e81b03c0686a6c0da1da1135a43d3d1b/src/video_core/macro_turing_jit.h). | Keep `Nitro.Switch` and experimental `Nitro.Switch2` separate. Do not describe Lichii’s global core constant as a four-core build; its comment documents title-specific core usage on a six-core emulated setup. | Verify Switch 1 affinity 0–3 and Switch 2-specific behavior separately; validate the hardware interpretation against additional primary documentation. | SOURCE_NOTES_VERIFIED; HARDWARE CROSS-CHECK REQUIRED; NITRO_VALIDATION_PENDING |

### Source-audit corrections that must be retained

1. **Lichii `EmuThread`:** `bootmanager.h` contains a forward declaration. The class definition is in `qt_common/render/emu_thread.h`.
2. **PCSX2 MTGS:** `MTGS.h` uses namespace `MTGS` and exports thread functions. Do not cite it as a class named `MTGS`.
3. **PPSSPP `IRInst`:** `IRInterpreter.h` contains a forward declaration. The actual struct definition is in `Core/MIPS/IR/IRInst.h`.
4. **Dolphin UberShader:** `UberShader` is a namespace in `UberShaderCommon.h`, not a class. That header alone does not establish the broader shader-stutter claim.
5. **xemu WHPX:** The absence of `accel/whpx/` does not mean the absence of a WHPX implementation. This commit builds WHPX from `target/i386/whpx` when `CONFIG_WHPX` is enabled. The top-level Meson logic makes the option Windows/x86-64 and required-header dependent; the WHPX implementation is present but conditional. Nitro integration and performance remain unproven.
6. **xemu `NV2AState`:** The structure definition is in `hw/xbox/nv2a/nv2a_int.h`; `nv2a.c` uses it.
7. **Lichii core count:** `NUM_CPU_CORES` is 6 in the cited commit. The adjacent comment says Switch 1 applications use cores 0–3 while Switch 2 applications may request 0–5. Do not simplify this into “Lichii’s Switch 1 build has four cores.”
8. **Per-file licensing:** The cited xemu NV2A internal header contains an LGPL-2.1-or-later notice. A repository root license is not sufficient to clear individual files or dependencies for reuse. Continue the separate per-file/dependency legal audit.

### Status vocabulary

- **SOURCE_SYMBOLS_VERIFIED:** The cited file and symbol were found at the pinned commit.
- **CLAIM_NARROWED / PRIOR INFERENCE CORRECTED:** The symbol exists, but the earlier prose overstated or mislocated what the source proves.
- **NITRO_VALIDATION_PENDING:** No NitroCore implementation or test has yet demonstrated the adaptation.
- **NITRO SPIKE REQUIRED:** The source supports a candidate approach, but a separate Nitro-specific feasibility benchmark is required.
- **HARDWARE CROSS-CHECK REQUIRED:** The emulator source comment is verified, but it is not, by itself, a primary hardware specification.

No row’s source verification means that Nitro has implemented or validated that feature.

---

## 4. Repository hygiene and baseline integration

### Repository organization

- Keep one canonical copy of the Phase 1 REA reports. Before deleting duplicate folders, compare their content hashes and confirm that no unique report exists in either copy.
- Keep the nine Phase 2 baseline documents and this corrected engineering review as the architecture history until v2.1 is signed off.
- After approval, place the governing specification set under one canonical docs directory and update all intra-repository links in one controlled change.
- Do not delete the original research reports merely to reduce duplication until the canonical copy has been verified.

### Required baseline updates

After the corrected review is accepted, propagate it into the affected baseline documents:

- **01:** evidence status vocabulary and source traceability.
- **02:** RCU/epoch-based `ProcessExceptionDispatcher` contract and standard graphics names.
- **03:** three-level CPU dispatch, independent feature detection, floating-point parity, and W^X code-cache rules.
- **04:** process-level fault dispatcher and safe virtual-memory teardown.
- **05:** corrected RHI fallbacks, shader lowering, device loss, and accuracy tiers.
- **07:** complete C ABI v1 contract.
- **08:** corrected Xbox WHPX evidence, spike criteria, and evidence/legal status boundaries.
- **09:** corrected architectural status and M1–M10 roadmap.

Document **06** should also be checked for any AVX2/FMA3 assumptions and the Switch/Switch 2 profile wording. No baseline should be labelled frozen until the integrated set is reviewed together.

### Sign-off gate

Phase 2.1 can be marked approved for implementation planning only after:

1. The nine documents agree on names, ABI types, lifecycle rules, renderer tiers, and milestone ownership.
2. The VEH lifetime protocol is reviewed as a concurrency design, not merely accepted from pseudocode.
3. The ABI header compiles as C and C++, and the managed/native layout tests pass.
4. The evidence matrix remains pinned to exact commits and its claim statuses are understood.
5. M1, M2, and M3 pass before production console hardware work begins.

**Final recommendation:** Corrected Phase 2.1 is suitable to drive the baseline integration pass. It is not yet a frozen production specification. Start M1 after the integrated v2.1 documents are reviewed; keep the Original Xbox WHPX comparison as a later, explicitly measured feasibility spike.
