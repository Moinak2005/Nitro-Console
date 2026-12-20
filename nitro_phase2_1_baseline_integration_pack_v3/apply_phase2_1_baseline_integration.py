#!/usr/bin/env python3
"""
Nitro Console Phase 2.1 baseline integration helper.

Run from the repository root:
    py apply_phase2_1_baseline_integration.py --root .          # dry run
    py apply_phase2_1_baseline_integration.py --root . --apply  # write changes

The script is intentionally conservative:
- validates the expected nine source documents before writing;
- creates timestamped backups;
- applies deterministic, idempotent edits;
- appends a Phase 2.1 integration section to each baseline document;
- does not commit or push to GitHub.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import shutil
import sys
from datetime import datetime
from pathlib import Path

DOCS_DIR = Path("NitroConsole_Phase2_Validation")
EXPECTED_BLOB_SHAS = {
    "01_ARCHITECTURE_VALIDATION.md": "552a247e3bcd994ec55d0c5ddb7e29d3125d76b5",
    "02_SHARED_CORE_DESIGN.md": "d7412cf8e936bcb6cf4e14a42eadc2863c8bd8ad",
    "03_CPU_EXECUTION_DESIGN.md": "882b07e285229af9490473f1d77879f8569baf03",
    "04_MEMORY_AND_BUS_DESIGN.md": "1db87d99ad4114d34f18c8f332ac54a0ed1715e8",
    "05_GRAPHICS_AND_SHADER_DESIGN.md": "c1777d68765c4564fe262640bcb10e77b643b039",
    "06_CONSOLE_PROFILE_DESIGN.md": "0bb46aedaac819c79d24c8601d57c4635f450a53",
    "07_NATIVE_HOST_INTEGRATION.md": "f365a5a540ef600e282f4a3bd199ea87a421d340",
    "08_IMPLEMENTATION_FEASIBILITY.md": "9bff03d7332e64c05d89f29758e9840072033acc",
    "09_FINAL_MASTER_ARCHITECTURE.md": "2a63890d2e7a14ac57460f6368e3ac4d3da74a7d",
}

FILES = [
    "01_ARCHITECTURE_VALIDATION.md",
    "02_SHARED_CORE_DESIGN.md",
    "03_CPU_EXECUTION_DESIGN.md",
    "04_MEMORY_AND_BUS_DESIGN.md",
    "05_GRAPHICS_AND_SHADER_DESIGN.md",
    "06_CONSOLE_PROFILE_DESIGN.md",
    "07_NATIVE_HOST_INTEGRATION.md",
    "08_IMPLEMENTATION_FEASIBILITY.md",
    "09_FINAL_MASTER_ARCHITECTURE.md",
]
MARKER = "## Phase 2.1 Integration — v2.1 authoritative corrections"

REPLACEMENTS = {
"01_ARCHITECTURE_VALIDATION.md": [
    (
        "- **Verified Source Reality (`repos/xemu/accel/meson.build`):** xemu's `accel/` build includes `tcg`, `hvf`, `kvm`, `xen`, `stubs`, and **`mshv`**—there is **no `accel/whpx/` directory** (only legacy QEMU `target/i386/whpx` target hooks).",
        "- **Verified Source Reality:** The pinned xemu commit has a conditional QEMU WHPX implementation under `target/i386/whpx/` (`whpx-all.c`, `whpx-accel-ops.c`, and its Meson rules). `accel/meson.build` also includes `mshv`, but that file is not the complete location for architecture-specific accelerator backends. WHPX is enabled only when the Windows x86-64 configuration and required headers are available. This proves upstream implementation presence, not Nitro compatibility or performance."
    ),
    (
        "| Windows `WHPX` as drop-in near-native backend for Original Xbox | `UNPROVEN` | Not validated in xemu's `accel/meson.build` (`mshv` present); requires prototype spike |",
        "| Windows `WHPX` as drop-in near-native backend for Original Xbox | `UNPROVEN` | xemu has a conditional WHPX implementation under `target/i386/whpx`; Nitro integration, guest-device exits, determinism, and performance still require a prototype spike |"
    ),
    (
        "### Correction A — xemu: `WHPX` vs. `MSHV` Conflation (`UNPROVEN`)",
        "### Correction A — xemu: WHPX Build-Path and Nitro Feasibility (`UNPROVEN`)"
    ),
    (
        "- **Phase 2 Resolution:** Reclassify Windows `WHPX` for `Nitro.Xbox` as **`UNPROVEN` / `NEW_IMPLEMENTATION`**. Require a formal comparison and experimental spike evaluating **x86 Interpreter vs. x86 Dynamic Recompiler vs. Hardware Virtualization (`WHPX`/`MSHV`)** against Xbox's Ring-0 execution model, MMIO/PIO trap frequency, 64 MB UMA dirty-page tracking, and reset-vector real-mode transitions.",
        "- **Phase 2 Resolution:** Keep WHPX as a real candidate, not a presumed solution. Require a formal comparison of x86 Interpreter, x86 Dynamic Recompiler, WHPX, and MSHV against Xbox's Ring-0 execution model, MMIO/PIO trap frequency, UMA dirty-page tracking, reset-vector behavior, host prerequisites, deterministic debugging, and measured frame time."
    ),
    (
        "- `src/core/hardware_properties.h` explicitly documents: *\"Switch 1 applications get cores 0..3. Switch 2 applications ask for 0..5... so emulate six.\"*",
        "- `src/core/hardware_properties.h` sets `NUM_CPU_CORES = 6` for the emulated setup and comments that Switch 1 applications use cores `0..3` while Switch 2 applications may request `0..5`. Do not describe the global constant as a four-core build."
    ),
    (
        "| Separate `Nitro.Switch` (Tegra X1) vs. experimental `Nitro.Switch2` | `VERIFIED` | Directly confirmed in Lichii `hardware_properties.h` and `macro_turing_jit.h` |",
        "| Separate `Nitro.Switch` (Tegra X1) vs. experimental `Nitro.Switch2` | `SOURCE-SUPPORTED / NITRO-UNVALIDATED` | Lichii source comments distinguish title core usage and identifies TU104/GA10x MME; confirm hardware interpretation separately |"
    ),
],
"02_SHARED_CORE_DESIGN.md": [
    (
        "`SoftwareBlitPresenter`",
        "`SoftwareFramePresenter`"
    ),
    (
        "(`has_rov`, `has_interlock`, `has_bindless`, `has_fp16`)",
        "(`supports_rov`, `supports_fragment_shader_interlock`, `supports_bindless_descriptors`, `supports_fp16`)"
    ),
    (
        "- **Strict Enforcement:** No `NitroCore` module may store per-session state in `static` or `thread_local` globals (except the thin Windows VEH trampoline table, which registers/unregisters the active `ConsoleSession*` deterministically on session start/stop).",
        "- **Strict Enforcement:** No `NitroCore` module may store per-session state in `static` or `thread_local` globals. The only process-wide exception mechanism is the host-owned `ProcessExceptionDispatcher`; it routes faults through an immutable, atomically published range table and a reviewed RCU/epoch or hazard-pointer lifetime protocol. Profile DLLs never register or remove VEH handlers."
    ),
],
"03_CPU_EXECUTION_DESIGN.md": [
    (
        "    ├── x86-64 / AVX2 / FMA3 Emitter Utilities (Xbyak / AsmJit)",
        "    ├── HostCpuCapabilities + x86-64 SSE2 baseline emitter; optional AVX2 and independently gated FMA3/BMI extensions (Xbyak / AsmJit)"
    ),
    (
        "Because xemu's `accel/meson.build` builds `mshv` (not a dedicated `accel/whpx/` directory), Nitro Console must evaluate all three x86 execution options before committing:",
        "The pinned xemu commit contains a conditional WHPX backend under `target/i386/whpx/` as well as MSHV support. Nitro Console must evaluate the interpreter, custom x86 JIT, WHPX, and MSHV independently before committing:"
    ),
    (
        "**Decision Gate:** Build the **x86 Interpreter** first for Cromwell/hardware bring-up, then run a 2-week **Phase 2 Spike** measuring VM-exit frequency and frame times under `WHPX` vs. a prototype x86-32 JIT before selecting the production default for `Nitro.Xbox`.",
        "**Decision Gate:** Build the **x86 Interpreter** first for Cromwell/hardware bring-up. Then benchmark WHPX, MSHV, and a prototype x86-32 JIT using the same guest workload, device model, VM-exit/MMIO/PIO counters, correctness tests, determinism checks, host prerequisites, and frame-time measurements before selecting the production default for `Nitro.Xbox`."
    ),
],
"04_MEMORY_AND_BUS_DESIGN.md": [
    (
        "3. **`FaultInterceptor` (Windows VEH):** Registers the active `ConsoleSession`'s fault callback on session start and unregisters it on session stop—enabling MMIO trapping, fastmem backpatching, or GPU write-watch dirty-page notification without coupling `Nitro.Memory` to any console's registers.",
        "3. **`FaultInterceptor` (Windows VEH):** Uses the host-lifetime `ProcessExceptionDispatcher`. Profile DLLs do not call `AddVectoredExceptionHandler` or `RemoveVectoredExceptionHandler`. Session ranges are published through immutable snapshots; reader lifetime is protected by a reviewed RCU/epoch or hazard-pointer protocol. Unregistration prevents new dispatch, waits for all readers that may hold the old snapshot to quiesce, then releases callback contexts before profile unload."
    ),
    (
        "- **Deterministic Teardown:** Every `SharedMemorySection` and `VirtualAddressSpace` uses RAII destructors owned by `ConsoleSession`—ensuring even a 512 GB sparse Switch reservation is 100% unmapped before `FreeLibrary()` runs.",
        "- **Deterministic Teardown:** Every `SharedMemorySection` and `VirtualAddressSpace` uses RAII destructors owned by `ConsoleSession`. Document minimum Windows versions for `VirtualAlloc2`/`MapViewOfFile3`; provide a tested fallback or a clear unsupported result. A large sparse reservation must be validated on supported Windows builds and fully released before `FreeLibrary()`."
    ),
],
"05_GRAPHICS_AND_SHADER_DESIGN.md": [
    (
        "**Full CPU Software GS Renderer** (AVX2) for broken/exotic blend games",
        "**CPU Software GS Renderer** with runtime-dispatched AVX2 optimization, SSE2 baseline, and scalar reference fallback for broken/exotic blend games"
    ),
    (
        "(when `has_rov`/`has_interlock`)",
        "(when `GfxCapabilities::supports_rov` / `supports_fragment_shader_interlock`)"
    ),
    (
        "- **FP16 / INT64 Missing:** `Nitro.Switch` activates `lower_fp16_to_fp32` / `lower_int64_to_int32` IR passes automatically based on `GfxCapabilities`.",
        "- **FP16 / INT64 Missing:** FP16-to-FP32 lowering is permitted only when guest rounding and conversion semantics are preserved. INT64 must use native 64-bit operations or a correct pair-of-32-bit/software implementation; a generic INT64-to-INT32 lowering is not valid."
    ),
],
"06_CONSOLE_PROFILE_DESIGN.md": [
    (
        "AVX2 Software GS",
        "runtime-dispatched AVX2/SSE2 Software GS with scalar reference fallback"
    ),
    (
        "ROV/interlock + `SoftwareFramePresenter`",
        "capability-gated ROV/interlock paths with validated multi-pass or software fallback + `SoftwareFramePresenter`"
    ),
],
"07_NATIVE_HOST_INTEGRATION.md": [
    (
        "int32_t            Nitro_Pause(NitroSessionHandle s, bool paused);",
        "int32_t            Nitro_Pause(NitroSessionHandle s, uint32_t paused);"
    ),
    (
        "void               Nitro_ResizeViewport(NitroSessionHandle s, uint32_t width, uint32_t height, float dpi);",
        "int32_t            Nitro_ResizeViewport(NitroSessionHandle s, uint32_t width, uint32_t height, float dpi);"
    ),
    (
        "void               Nitro_PushInputState(NitroSessionHandle s, uint32_t port, const NitroPadState* state);",
        "int32_t            Nitro_PushInputState(NitroSessionHandle s, uint32_t port, const NitroPadState* state);"
    ),
],
"08_IMPLEMENTATION_FEASIBILITY.md": [
    (
        "| `Nitro.Xbox` CPU Backend (`WHPX`/`MSHV` vs. x86-32 JIT) | **`UNPROVEN`** | **Requires Phase 2 Spike** before architecture commitment |",
        "| `Nitro.Xbox` CPU Backend (interpreter / x86-32 JIT / WHPX / MSHV) | **`UNPROVEN`** | xemu's pinned commit includes a conditional WHPX backend under `target/i386/whpx`; Nitro integration and comparative performance require a Phase 2 spike |"
    ),
],
"09_FINAL_MASTER_ARCHITECTURE.md": [
    (
        "# 09 — Final Approved Master Architecture (Nitro Console — Post-Validation)",
        "# 09 — Architectural Baseline (Nitro Console — v2.1 Pre-Implementation)"
    ),
    (
        "**Status:** Phase 2 Validated Specification (Incorporating All Phase 1 Corrections A–F & Feasibility Labels)",
        "**Status:** Architectural baseline, pending Phase 2.1 integration sign-off and M1–M3 validation. Not yet a frozen production specification."
    ),
    (
        "Vulkan & D3D12 | GfxCapabilities | AsyncPipelineCompiler | ShaderIR/Writer | VertexJit | SoftwareFramePresenter",
        "Vulkan & D3D12 | GfxCapabilities::supports_* | AsyncPipelineCompiler | ShaderIR/Writer | VertexJit | SoftwareFramePresenter"
    ),
    (
        "x64/AVX2 Emitters | CodeCache | ExclusiveMonitorFramework",
        "x64 SSE2 baseline + optional AVX2 emitters | HostCpuCapabilities | W^X CodeCache | ExclusiveMonitorFramework"
    ),
],
}

ADDENDA = {
"01_ARCHITECTURE_VALIDATION.md": r"""
## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes conflicting earlier statements in this report.

### Evidence status and source claims
Use these statuses in the evidence matrix:
- `SOURCE_SYMBOLS_VERIFIED`: exact file and symbol found at the pinned upstream commit.
- `CLAIM_NARROWED`: symbol exists, but the original description overstated what it proves.
- `NITRO_VALIDATION_PENDING`: Nitro's own implementation and tests have not passed.
- `NITRO_SPIKE_REQUIRED`: a candidate requires a Nitro-specific experiment or benchmark.
- `HARDWARE_CROSS_CHECK_REQUIRED`: emulator-source comments are not sufficient as primary hardware documentation.

Upstream symbol verification is not proof of Nitro implementation, cycle accuracy, correctness, legal reuse, or performance. The evidence matrix has seven displayed columns: Decision/Claim plus six traceability fields.

### Corrected xemu / WHPX finding
The pinned xemu commit `fdffc507c77e8bb41431798aef0e628ce23bfa1f` has a real, conditional QEMU WHPX backend under `target/i386/whpx/`, including `whpx-all.c` and build rules. `accel/meson.build` also includes MSHV but is not the complete location of architecture-specific accelerator implementations. WHPX is a real candidate, while Nitro integration, device exit behavior, determinism, host prerequisites, and performance remain unproven.

### Corrected Lichii core-count interpretation
The cited Lichii `hardware_properties.h` defines `NUM_CPU_CORES = 6` for its emulation setup and comments that Switch 1 titles use guest cores 0–3 while Switch 2 titles may request 0–5. Keep `Nitro.Switch` (Tegra X1) and experimental `Nitro.Switch2` separate. Do not describe the global constant as proof that the source is a four-core build.
""",
"02_SHARED_CORE_DESIGN.md": r"""
## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes conflicting earlier statements in this document.

### ProcessExceptionDispatcher contract
Windows VEH is process-wide. A single host-lifetime `ProcessExceptionDispatcher` owns the VEH registration. Profile DLLs must never install or remove VEH handlers. Each session registers guest fastmem/MMIO/write-watch address ranges in an immutable snapshot table. Readers use a reviewed RCU/epoch or hazard-pointer protocol; writers publish a replacement snapshot and wait for every reader that could hold the previous snapshot to quiesce before reclaiming entries or callback contexts. A stand-alone `active_calls` counter is not sufficient unless acquisition and retirement are proven race-free.

The VEH hot path must not allocate, take blocking locks, invoke managed code, perform I/O, or propagate C++ exceptions. Fault callbacks are native, bounded, `noexcept`, and exception-context-safe. `DestroySession` stops and joins all profile workers, prevents new API calls, waits for in-flight calls and fault readers, unregisters ranges, and guarantees no profile code or callback can be entered after it returns and before `NativeLibrary.Free`.

### Host CPU and JIT baseline
Define three execution levels: scalar/interpreter reference; mandatory x86-64 SSE2 baseline; optional AVX2 optimized path. Detect AVX/AVX2 using CPUID and verify OSXSAVE/XCR0 XMM+YMM state before executing AVX code. FMA3, BMI1, BMI2, POPCNT, MOVBE, and other extensions are independent flags. FMA contraction can alter rounding, so guest floating-point parity must be defined and tested per guest ISA. Code-cache pages follow W^X, instruction-cache flush, invalidation, and safe reclamation rules.

### Graphics naming
Use `SoftwareFramePresenter` and `GfxCapabilities::supports_*` consistently. Vulkan and D3D12 capabilities are queried separately; they are not assumed equivalent.
""",
"03_CPU_EXECUTION_DESIGN.md": r"""
## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes conflicting host-ISA, Xbox-backend, and code-cache statements earlier in this document.

### HostCpuCapabilities and execution levels
Use three execution levels:
1. **Reference:** scalar C++ and guest interpreter.
2. **Baseline native:** x86-64 SSE2, without AVX/FMA/BMI assumptions.
3. **Optimized native:** AVX2 where CPU and OS support are both confirmed.

FMA3, BMI1, BMI2, POPCNT, MOVBE, SSSE3, and SSE4.x are independent feature flags. Query the maximum CPUID leaf before reading feature leaves. Execute XGETBV only after OSXSAVE is confirmed. AVX/AVX2 requires the relevant CPU feature bits and XCR0 XMM/YMM state; FMA3 must be checked independently.

FMA contraction can change guest-visible floating-point rounding. Define precision, rounding, NaN, denormal, and saturation behavior per guest CPU. Compare interpreter and JIT state on a named deterministic corpus; require exact parity where the guest semantics require it. Do not promise blanket bit-identical floating-point output across all host paths.

### W^X code-cache rules
Emit into writable, non-executable pages; transition to executable/read-only before running; flush the instruction cache after emission or patching. Invalidate blocks with generation/epoch tracking, unlink jump-table references safely, and reclaim pages only after no execution thread can still be inside them. Dual-mapped RW/RX memory is an optional optimization requiring separate security/mitigation review, not the default strict W^X policy.

### Original Xbox backend correction
The pinned xemu source contains a conditional WHPX implementation under `target/i386/whpx/`, in addition to MSHV. WHPX is therefore a real candidate, not an absent upstream backend. Keep the interpreter as bring-up/reference, then compare WHPX, MSHV, and a custom x86-32-to-x86-64 JIT using common guest workloads, correctness, MMIO/PIO exit counts, determinism, host prerequisites, and frame-time measurements. The spike decides Nitro feasibility; source presence alone does not.
""",
"04_MEMORY_AND_BUS_DESIGN.md": r"""
## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes the earlier per-session VEH registration description.

### Process-wide fault routing and teardown
`FaultInterceptor` is a client of the host-owned process-wide `ProcessExceptionDispatcher`; it does not install a separate VEH handler per profile. The dispatcher publishes immutable address-range snapshots. Reader lifetime is protected by a reviewed RCU/epoch or hazard-pointer protocol. Registration/unregistration is serialized on the writer side; a published replacement excludes retiring ranges, and the old snapshot plus callback contexts are reclaimed only after all possible readers have quiesced.

`DestroySession` must stop/join all profile worker threads, prevent new exported calls, wait for outstanding native calls/fault readers, unregister ranges, and prove that no callback or instruction pointer can enter profile code before DLL unload. The handler hot path must be bounded and avoid allocation, blocking locks, managed callbacks, and I/O.

### Windows memory API support
Document minimum supported Windows versions for `VirtualAlloc2` and `MapViewOfFile3`. Provide a tested fallback using supported primitives where feasible, or report a clear unsupported capability. Validate large sparse virtual reservations on each supported Windows configuration rather than assuming that a 512 GB reservation always succeeds.
""",
"05_GRAPHICS_AND_SHADER_DESIGN.md": r"""
## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes earlier fallback and capability assumptions.

### Canonical names and capability query
Use `SoftwareFramePresenter` and `GfxCapabilities::supports_*` consistently. Vulkan and D3D12 feature discovery is API-specific; do not infer feature parity between the two backends.

### Correct shader fallback semantics
FP16-to-FP32 lowering is allowed only where guest rounding and conversion points remain correct. A generic `INT64`-to-`INT32` lowering is invalid; use native 64-bit operations or a correct pair-of-32-bit/software implementation.

### Ordered operations and renderer tiers
ROV and fragment interlock are usable only after exact feature and driver checks. Multi-pass barriers or native render-target fallbacks are acceptable only when console-specific tests prove matching ordering, blending, depth, and framebuffer-feedback semantics. Otherwise use a validated software renderer or report the mode unsupported. Each profile reports one of: validated hardware path, validated alternate hardware path, software path, or unsupported.

### Presenter, device loss, and accuracy
`SoftwareFramePresenter` consumes a CPU-owned frame buffer with explicit format, pitch, dimensions, and lifetime. A GPU upload is an optional presentation route, not a device-independent fallback. Treat Vulkan out-of-date/suboptimal swapchain statuses separately from device loss; treat D3D12 device removal/reset separately and record the removal reason. Quiesce submissions/workers before recreating device-dependent resources. If recovery fails, leave the session in a safe reported state.

Software reference output is compared exactly. Hardware output uses per-feature tolerances and mismatch limits; PSNR/SSIM are supplemental only. Test blending, depth, dithering, mask bits, alpha test, and framebuffer feedback separately.
""",
"06_CONSOLE_PROFILE_DESIGN.md": r"""
## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes any fixed AVX2 assumption in profile-specific software renderers.

### Host CPU fallback
The PS2 software GS and any other SIMD-optimized software renderer must use runtime dispatch: AVX2 only when CPU and OS state support it, SSE2 as the x86-64 baseline, and a scalar/reference path. A profile must not require FMA3 merely because AVX2 is available. Define guest-visible floating-point behavior and test optimized paths against the reference renderer.

### Switch source interpretation
`Nitro.Switch` remains the Switch 1 Tegra X1 profile with its guest application core topology represented as cores 0–3. The cited Lichii source has a six-core emulation setup (`NUM_CPU_CORES = 6`) because it also handles Switch 2 titles; its comments distinguish Switch 1 title usage from Switch 2 usage. This source detail does not merge Switch 2 hardware into the Switch 1 profile. Keep `Nitro.Switch2` quarantined and deferred.
""",
"07_NATIVE_HOST_INTEGRATION.md": r"""
## Phase 2.1 Integration — v2.1 authoritative ABI and lifecycle contract

This section is normative and supersedes the earlier illustrative C ABI block above. The earlier block is retained as history only.

### Binary ABI rules
- The supported ABI target for v1 is Windows x64. Define `NITRO_CALL` explicitly as `__cdecl` on Windows and define `NITRO_API` for exports/imports. Every export uses `extern "C"` and a stable export list.
- All ABI scalar result and enum-like fields use fixed-width integer types. Define `NitroResult` as `int32_t` and named values as macros/constants; do not expose C enums as ABI storage or return types. `Nitro_Pause` takes `uint32_t paused` (0 resume, 1 pause).
- Use pack-8 layout. Every public struct begins with `uint32_t struct_size` and `uint32_t abi_version`. Add native `static_assert(sizeof/offsetof)` tests and managed `Marshal.SizeOf/Marshal.OffsetOf` tests.
- Do not require `struct_size == sizeof(current struct)`. Reject structures smaller than the required version prefix; accept larger append-only structures and ignore unknown trailing fields. Never write output fields beyond caller-provided `struct_size`.
- Reject incompatible ABI major versions. Define minor-version feature availability and do not call unavailable exports or access unadvertised fields.
- Strings are UTF-8 and NUL-terminated. Inputs are borrowed only for the call; native code copies anything retained. Output strings use caller-owned buffers; `Nitro_GetLastError` reports numeric error and required message bytes and NUL-terminates when capacity is nonzero.
- `Nitro_CreateSession` initializes `*out_session = NULL` before work. All exports catch C++ exceptions and translate errors; none cross the ABI. If library loading or export resolution fails, the host reports the loader error because `Nitro_GetLastError` is unavailable when the DLL did not load.
- Callbacks and `user_data` remain valid until Destroy returns. Native code invokes callbacks without internal locks and catches failures. Managed callbacks catch managed exceptions and enqueue UI work.
- The host must not synchronously Stop or Destroy inside a callback; enqueue that command for execution after callback return to prevent self-join.
- Stop joins every session worker and guarantees no callbacks after it returns. Destroy serializes against all other calls using the handle, unregisters fault ranges, waits for in-flight calls/readers, releases resources, and guarantees no profile code can be entered after return.

### Required ABI structures and exports
The normative header contains `NitroSessionConfig`, `NitroViewportInfo`, `NitroTitleInfo`, `NitroPadState`, and `NitroHostCallbacks`, each with the size/version prefix. It exports ABI/version probing, caller-buffered last-error retrieval, title metadata probing, session create/load/start/pause/stop/destroy, viewport resize, input push, runtime setting, and save/load-state functions. `Nitro_GetLastError(NULL, ...)` reads the calling thread's last create/probe error. The complete header must be compiled as both C and C++ and tested from C# before M1 passes.
""",
"08_IMPLEMENTATION_FEASIBILITY.md": r"""
## Phase 2.1 Integration — v2.1 authoritative feasibility corrections

This section supersedes earlier claims that infer absence of WHPX from the `accel/` directory alone.

### Original Xbox execution
The pinned xemu commit contains a conditional QEMU WHPX backend under `target/i386/whpx/`, with Windows/x86-64 and required-header build gates. Its presence makes WHPX a legitimate candidate. It does not prove that Nitro's Xbox device model, reset behavior, MMIO/PIO exits, save-state model, determinism, or performance are compatible. Keep the comparison spike mandatory: interpreter for initial bring-up, then WHPX vs. MSHV vs. custom x86 JIT under common workloads.

### Additional engineering gates
- **VEH lifetime spike:** deterministic reader/unregister/reclamation race, two concurrent sessions, profile unload stress, and no callback after Destroy.
- **Host ISA spike:** mocked CPUID/XCR0 dispatch tests, SSE2 baseline, optional AVX2 and independent FMA/BMI flags, floating-point parity and concurrent JIT invalidation.
- **RHI fallback spike:** per-console ordered-blend/depth/feedback tests, software reference images, driver workarounds, swapchain recreation versus device-loss recovery.

### Source and licensing status
A pinned xemu NV2A internal header (`hw/xbox/nv2a/nv2a_int.h`) carries an LGPL-2.1-or-later notice. Continue the per-file and dependency audit; do not infer file licensing solely from a repository-level label. Source-symbol verification is not legal clearance and does not mean Nitro has implemented the feature.
""",
"09_FINAL_MASTER_ARCHITECTURE.md": r"""
## Phase 2.1 Integration — v2.1 authoritative baseline status

This section supersedes the original “Final Approved” status and the monolithic Phase 3A roadmap above.

### Baseline status
This document is **Architectural Baseline v2.1 — Pre-Implementation** until the corrected Phase 2.1 decisions are integrated and M1–M3 pass. It is not a frozen production specification. Keep the existing C# UI, library, and console selector unchanged.

### Shared runtime requirements
- One host-lifetime `ProcessExceptionDispatcher` uses immutable address-range snapshots and a reviewed RCU/epoch or hazard-pointer protocol. `DestroySession` joins workers, quiesces API calls and fault readers, unregisters ranges, and guarantees no profile code can be entered after return.
- `HostCpuCapabilities` selects scalar/interpreter reference, x86-64 SSE2 baseline, or optional AVX2. FMA3/BMI/other extensions are detected independently. W^X, instruction-cache flush, SMC invalidation, and safe code-page reclamation are mandatory.
- `Nitro.Gfx` uses `SoftwareFramePresenter` and `GfxCapabilities::supports_*`. Vulkan/D3D12 are queried independently. Only validated semantic fallbacks may be selected; otherwise report unsupported.
- The C ABI uses fixed-width result/scalar types, explicit calling convention and exports, pack-8 layout, versioned size-prefixed structs, UTF-8 caller-buffered strings, and strict callback/Stop/Destroy lifetime rules.

### M1–M10 implementation gates
1. **M1 — ABI PoC:** Stub DLL load/export discovery, ABI version negotiation, native/managed struct size+offset checks, struct round-trip, UTF-8/error-buffer behavior, and callback test.
2. **M2 — DLL lifecycle stress:** At least 100 warmed-up load/create/stop/destroy/unload cycles; handle/thread counts return to baseline, memory has no monotonic leak trend beyond documented runtime tolerance.
3. **M3 — Session/VEH isolation:** Two simultaneous sessions, race-tested range routing and reclamation, no cross-session dispatch, callbacks after Destroy, or use-after-unload.
4. **M4 — Memory primitives:** Aliasing, mirror, protection, dirty-tracking, OS-version, fallback, and deterministic-unmap tests.
5. **M5 — PS1 interpreter:** Named/versioned R3000A/GTE instruction, exception, memory, and timing corpus with expected traces.
6. **M6 — Software graphics:** Deterministic diagnostic frames through the CPU frame path and existing C# HWND; format, pitch, resize, and DPI tests.
7. **M7 — Audio/input:** Named audio and input fixtures, defined load/duration, underrun measurements, and reproducible pad events.
8. **M8 — PS1 boot:** Start with legal homebrew fixtures; any commercial-title test uses user-supplied content and records exact title/build/config. Test pacing, save-state round-trip, and teardown on the named corpus.
9. **M9 — JIT:** Interpreter parity on the M5 corpus for SSE2 and AVX2. Treat 5x speedup as a target on a named CPU-heavy benchmark, not a universal per-game gate.
10. **M10 — Hardware RHI:** Per-feature hardware/software accuracy tests; separate swapchain-out-of-date from device-loss; recover or leave a reported safe state without crashing the host.

### Sign-off
Freeze v2.1 only after all nine documents agree on names, ABI, lifecycle, renderer tiers, and milestone scope, and after M1–M3 pass. Keep Original Xbox WHPX/ MSHV/JIT benchmarking as a later measured decision gate. Do not begin full console hardware implementation before these gates.
""",
}

def apply_replacements(name: str, content: str) -> tuple[str, list[str]]:
    warnings = []
    for old, new in REPLACEMENTS.get(name, []):
        if old in content:
            content = content.replace(old, new, 1)
        elif new not in content:
            warnings.append(f"{name}: replacement anchor not found: {old[:100]!r}")
    return content, warnings

def main() -> int:
    parser = argparse.ArgumentParser(description="Integrate corrected Phase 2.1 decisions into the nine Nitro Console baseline docs.")
    parser.add_argument("--root", default=".", help="Repository root (default: current directory)")
    parser.add_argument("--apply", action="store_true", help="Write changes. Without this flag, only produce a diff preview.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    docs = root / DOCS_DIR
    missing = [name for name in FILES if not (docs / name).is_file()]
    if missing:
        print("ERROR: missing expected Phase 2 baseline files:")
        for name in missing:
            print(f"  - {docs / name}")
        return 2

    originals = {name: (docs / name).read_text(encoding="utf-8") for name in FILES}
    updated = {}
    warnings = []

    # Protect against applying this patch to a changed or different baseline.
    for name in FILES:
        # Normalize Windows CRLF checkouts back to Git's canonical LF text
        # before computing the blob hash.
        raw = originals[name].replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
        git_blob_sha = hashlib.sha1(
            b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
        ).hexdigest()
        expected_sha = EXPECTED_BLOB_SHAS[name]
        if git_blob_sha != expected_sha:
            warnings.append(
                f"{name}: baseline blob SHA mismatch; expected {expected_sha}, found {git_blob_sha}. "
                "Fetch/review the latest version before applying."
            )

    for name, original in originals.items():
        content, local_warnings = apply_replacements(name, original)
        warnings.extend(local_warnings)
        if MARKER not in content:
            content = content.rstrip() + "\n\n---\n\n" + ADDENDA[name].strip() + "\n"
        updated[name] = content

    print(f"Target: {docs}")
    print(f"Documents: {len(FILES)}")
    print(f"Mode: {'APPLY' if args.apply else 'DRY RUN'}")
    for name in FILES:
        diff = difflib.unified_diff(
            originals[name].splitlines(True),
            updated[name].splitlines(True),
            fromfile=f"a/{DOCS_DIR}/{name}",
            tofile=f"b/{DOCS_DIR}/{name}",
        )
        diff_text = "".join(diff)
        print(f"\n=== {name} ===")
        if diff_text:
            print(diff_text[:14000])
            if len(diff_text) > 14000:
                print("[diff preview truncated; full edits are represented in the script]")
        else:
            print("(no changes required; already integrated)")

    if warnings:
        print("\nWARNINGS:")
        for warning in warnings:
            print(" - " + warning)
        print("Review these anchors before applying; no files have been written.")
        return 1

    if not args.apply:
        print("\nDRY RUN ONLY. Inspect the diff, then rerun with --apply.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = docs / f"_phase2_1_preintegration_backup_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=False)
    for name in FILES:
        shutil.copy2(docs / name, backup_dir / name)

    for name in FILES:
        temp = docs / (name + ".tmp")
        temp.write_text(updated[name], encoding="utf-8", newline="\n")
        temp.replace(docs / name)

    print(f"\nApplied successfully. Backups: {backup_dir}")
    print("Next: run `git diff --check` and review `git diff -- NitroConsole_Phase2_Validation`.")
    print("This script does not create a commit or push changes.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
