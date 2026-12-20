# Nitro Console — Phase 2.1 Engineering Review & Cross-Document Validation

**Document Status:** Engineering Review Gate (Pre-Implementation)
**Baseline Reviewed:** Phase 2 Validation Suite (`01_ARCHITECTURE_VALIDATION.md` – `09_FINAL_MASTER_ARCHITECTURE.md`)
**Baseline Treatment:** `09_FINAL_MASTER_ARCHITECTURE.md` is treated as the **Current Architectural Baseline**, NOT yet an immutable production specification. Production coding begins only after all Phase 2.1 findings below are integrated and signed off.

---

## 1. Cross-Document Consistency Audit (All 9 Phase 2 Documents)

Inspecting all nine Phase 2 documents side-by-side surfaced **7 concrete cross-document inconsistencies and underspecified contracts** that must be reconciled before writing `NitroCore`:

| # | Documents Affected | Discrepancy / Defect Found | Required Phase 2.1 Resolution |
| :--- | :--- | :--- | :--- |
| **1** | `02_SHARED_CORE_DESIGN.md` (L41) vs. `04_MEMORY_AND_BUS_DESIGN.md` (L12) | Both describe a single *"active `ConsoleSession*`"* registered in the Windows VEH trampoline. Because Windows VEH is **process-wide**, a single-session pointer fails under multi-window/background sessions and risks calling into an unloaded profile DLL. | Replace with a process-level **`ProcessExceptionDispatcher`** using thread-safe address-range registration and quiescent-state teardown before `FreeLibrary()` (Section 2A). |
| **2** | `03_CPU_EXECUTION_DESIGN.md` (L27), `05` (L30), `06` (L31), `09` (L29, L71) | Host x86-64 codegen and Software GS assume **AVX2/FMA3** without a baseline ISA floor, runtime CPUID dispatch, or SSE2/scalar fallback. | Add **`HostCpuCapabilities`** runtime detection with 4-tier fallback (AVX2/FMA3 → SSE2 baseline → scalar/interpreter) + explicit `W^X` code-cache protection (Section 2B). |
| **3** | `02_SHARED_CORE_DESIGN.md` (L22) vs. `05_GRAPHICS_AND_SHADER_DESIGN.md` (L13–22, L35) | **Naming drift:** `02` calls the presenter `SoftwareBlitPresenter` while `05`/`06`/`08`/`09` call it `SoftwareFramePresenter`; capability flags alternate between `has_rov`/`has_interlock` (`02`, `05` L35) and `supports_rov`/`supports_fragment_shader_interlock` (`05` L13–15). Also missing device-loss recovery, driver workaround table, and rendering accuracy test contracts. | Standardize on **`SoftwareFramePresenter`** and **`GfxCapabilities::supports_*`**, and formally define all 7 Vulkan/D3D12 fallback and recovery contracts (Section 2C). |
| **4** | `07_NATIVE_HOST_INTEGRATION.md` (L25–61) | `Nitro_Pause` uses C `bool` (unsafe ABI width across compilers/P/Invoke); `NitroSessionConfig`, `NitroTitleInfo`, and `NitroPadState` are referenced but **undefined**; missing struct sizing/versioning, error codes, string ownership, callback lifetime, `Stop`/`Destroy` sync, and DLL load failure semantics. | Replace with complete **ABI v1 (`nitro_core_abi.h`)** using explicitly sized integer types only (`uint8_t`/`int32_t`/`uint32_t`/`uint64_t`) and full lifecycle contracts (Section 2D). |
| **5** | `09_FINAL_MASTER_ARCHITECTURE.md` (L68–69) | Phase 3A bundles C ABI, C# interop, `ConsoleSession`, 3-tier config, `Nitro.Memory`, `CycleEventScheduler`, `Nitro.Gfx` (Vulkan + D3D12 + SW), `Nitro.Audio`, AND full `Nitro.PS1` (interpreter + JIT + HW/SW GPU + SPU) into a single monolithic milestone. | Decompose Phase 3A into **10 atomic, independently verifiable milestones (M1–M10)** with explicit pass/fail acceptance criteria (Section 2E). |
| **6** | `01_ARCHITECTURE_VALIDATION.md` & `08_IMPLEMENTATION_FEASIBILITY.md` | Feasibility labels (`VERIFIED`, `ADAPTABLE`, etc.) lacked file/symbol-level source citations and validation tests, risking conflating *"exists upstream"* with *"proven in NitroCore"*. | Add mandatory 6-column **Evidence Traceability Matrix** (`Source Evidence \| Source Commit \| Source File and Symbol \| Nitro Adaptation \| Validation Test \| Status`) (Section 3). |
| **7** | `09_FINAL_MASTER_ARCHITECTURE.md` (L1–3) | Title/status reads *"Final Approved Master Architecture"*, overstating readiness prior to Phase 2.1 resolution and pre-implementation spikes. | Re-title as **Architectural Baseline (v2.1 Pre-Implementation)**; promote to Frozen Spec only after Phase 2.1 edits and M1–M3 validation pass. |

---

## 2. Detailed Engineering Resolutions (Issues A–E)

### 2A. Process-Level Session Isolation & Windows VEH Architecture
Windows Vectored Exception Handling (`AddVectoredExceptionHandler`) is **process-global**. Individual console profile DLLs (`NitroCore.<Profile>.dll`) MUST NEVER call `AddVectoredExceptionHandler` or `RemoveVectoredExceptionHandler` directly.

**Mandatory Design (`NitroHostRuntime.dll` or statically hosted C++ shim loaded for the lifetime of Nitro Console):**
1. **Single Process-Level Dispatcher (`ProcessExceptionDispatcher`):** Installed once per process by the persistent host runtime (never unloaded while any session exists).
2. **Explicit Address-Range Registration Table:**
   - Fixed-capacity lock-free / RCU-style table (e.g., 256 slots) of `FaultRangeEntry { uint64_t session_id; uintptr_t base; uintptr_t end; NitroFaultCallback fn; void* ctx; std::atomic<uint32_t> active_calls; }`.
   - On `STATUS_ACCESS_VIOLATION`, the VEH handler scans active entries for `fault_addr >= base && fault_addr < end`, atomically increments `active_calls` (rejecting entries marked `UNREGISTERING`), dispatches to `fn(ctx, fault_addr, is_write, context_record)`, and decrements `active_calls` on exit.
3. **Multi-Session Safety:** Multiple concurrent sessions (e.g., main window + background test session or dual-window debugging) own non-overlapping virtual reservations from `VirtualAlloc2`, so range dispatch routes every fault unambiguously to the owning session.
4. **Thread-Safe Registration & Guaranteed Pre-Unload Teardown:**
   - Registration/unregistration uses a write-side `SRWLOCK` while the VEH hot path performs lock-free atomic reads.
   - `UnregisterSessionRanges(session_id)` marks all matching entries `UNREGISTERING`, removes them from the active table, and **spins/waits until `active_calls == 0`** before returning—guaranteeing zero threads can execute code inside a profile DLL when `Nitro_DestroySession()` completes and C# calls `NativeLibrary.Free()`.
5. **Non-Emulation Fault Pass-Through:** Any fault outside registered session ranges immediately returns `EXCEPTION_CONTINUE_SEARCH` so .NET CLR exceptions, debugger breakpoints, and genuine host crashes remain unaffected.

**Acceptance Criteria:**
- Stress test with 2 simultaneous sessions hammering fastmem faults on 8 threads while repeatedly registering/unregistering ranges and unloading DLLs across 100 iterations produces **0 access violations, 0 deadlocks, and 0 leaked handlers**.

---

### 2B. Host CPU Compatibility & Executable Memory Layer (`HostCpuCapabilities`)
Nitro Console must run reliably across diverse Windows x86-64 machines—not solely modern AVX2/FMA3 laptops.

**Mandatory 4-Tier Execution & Feature Detection Contract:**
1. **Runtime Feature Detection (`HostCpuCapabilities::Detect()`):**
   - Queries `CPUID` (leaves `0x1`, `0x7`, `0x80000001`) plus `XGETBV` (`XCR0` OS support for YMM/ZMM state—preventing illegal-instruction crashes on OS/VM configurations where CPUID advertises AVX2 but OSXSAVE is disabled).
   - Populates immutable flags: `has_sse2` (mandatory x86-64 floor), `has_ssse3`, `has_sse4_1`, `has_sse4_2`, `has_avx`, `has_avx2`, `has_fma3`, `has_bmi1`, `has_bmi2`, `has_movbe`, `has_popcnt`.
2. **Tiered Backend Dispatch:**
   - **Tier 1 (Optimized):** AVX2 + FMA3 + BMI2 emitters (`Nitro.Jit` vector ops, Software GS AVX2 rasterizer).
   - **Tier 2 (Universal x86-64 Baseline):** Pure **SSE2** x86-64 emitter path and SSE2 software rasterizer—guaranteed to execute on 100% of 64-bit Windows CPUs.
   - **Tier 3 (Portable Reference Fallback):** Pure C++20 interpreter and scalar software renderer—always compiled, selectable via config or automatic fallback on unsupported/diagnostic environments.
3. **Executable Memory Protection (`W^X`) & Code-Cache Invalidation:**
   - `CodeCache` allocates pages via `VirtualAlloc(..., PAGE_READWRITE)` during block emission, flips to `PAGE_EXECUTE_READ` via `VirtualProtect` before execution (or uses dual-mapped RW/RX views via `MapViewOfFile3` where supported to eliminate per-block `VirtualProtect` syscalls), and calls `FlushInstructionCache(GetCurrentProcess(), ptr, size)` on every patched or emitted block.
   - **Invalidation Contract:** Self-modifying code (SMC) or guest icache invalidation marks target blocks invalid via epoch/page dirty flags, clears jump-table links atomically, and reclaims dead code pages only at safe execution checkpoints (never freeing a page while another core/thread is executing inside it).

**Acceptance Criteria:**
- Automated CI/local test suite runs `Nitro.Jit` and `SoftwareFramePresenter` under forced `--cpu-tier=avx2`, `--cpu-tier=sse2`, and `--cpu-tier=interpreter`, producing **bit-identical CPU register states** across all three tiers.

---

### 2C. Graphics RHI Fallback, Recovery & Accuracy Specification (`Nitro.Gfx`)
Standardized names across all docs: **`SoftwareFramePresenter`** (replacing `SoftwareBlitPresenter`) and **`GfxCapabilities::supports_*`** (replacing `has_*`). Because Vulkan and D3D12 expose asymmetric feature sets and driver quirks, `Nitro.Gfx` must enforce 7 explicit contracts:

| Contract | Vulkan Implementation | D3D12 Implementation | Mandatory Fallback / Behavior |
| :--- | :--- | :--- | :--- |
| **1. Capability Negotiation** | Probe `VkPhysicalDeviceFeatures2`, `EXT_fragment_shader_interlock`, `EXT_descriptor_indexing`, `KHR_shader_float16_int8` | Probe `CheckFeatureSupport` (`D3D12_FEATURE_D3D12_OPTIONS*`: `ROVsSupported`, `ResourceBindingTier`, `MinPrecisionSupport`) | Populate immutable `GfxCapabilities` at device init; profile selects highest valid tier without assuming parity between Vulkan and D3D12. |
| **2. Shader Translation Fallback** | Primary: Direct SPIR-V (`ShaderIr` → SPIR-V) | Primary: Direct DXIL (`ShaderIr` → DXIL via `dxcompiler`) | Missing FP16/INT64 → automatic `lower_fp16_to_fp32` / `lower_int64_to_int32` IR passes; cold cache → `AsyncPipelineCompiler` + UberShader/interpreter fallback. |
| **3. GPU Sync Fallback** | `EXT_fragment_shader_interlock` (pixel/sample ordered) | Rasterizer Ordered Views (`RasterizerOrderedTexture2D`) | When ROV/interlock is absent or broken on driver → automatic downgrade to **Multi-Pass Barriers / Native Render-Target path** (Xbox 360 EDRAM, PS2 GS) or **CPU Software Renderer**. |
| **4. Software Renderer Interface** | `SoftwareFramePresenter` uploads RGBA8/RGB555 staging buffer → blit to swapchain | Same `ISoftwareRenderer::PresentFrame(const NitroFrameBufferView&)` contract | Zero GPU shader compilation required; guaranteed usable for bring-up (M6), driver bugs, and exact-pixel accuracy tests. |
| **5. Device-Loss Recovery** | Detect `VK_ERROR_DEVICE_LOST` / `VK_ERROR_OUT_OF_DATE_KHR` on submit/present | Detect `DXGI_ERROR_DEVICE_REMOVED` / `DXGI_ERROR_DEVICE_RESET` | Pause emulation thread cleanly, tear down RHI device/swapchain, recreate device + reload disk PSO cache (or fall back to `SoftwareFramePresenter` after 2 consecutive losses), notify C# via `on_runtime_error`. |
| **6. Driver Workaround Table** | Keyed by `(vendor_id, device_id, driver_version)` | Keyed by `(DXGI_ADAPTER_DESC1.VendorId, LUID/driver version)` | Explicitly disables broken driver features (e.g., Intel/AMD interlock bugs, broken geometry shaders, faulty pipeline cache blobs) and logs active workarounds. |
| **7. Rendering Accuracy Tests** | Automated headless offscreen capture (`Vulkan`, `D3D12`, `Software`) | Automated headless offscreen capture | Compare HW output vs. `SoftwareFramePresenter` golden frames (exact hash for SW, PSNR/SSIM/pixel-tolerance threshold for HW) on blending, depth, dithering, and alpha-test suites. |

---

### 2D. Formal C ABI v1 Contract (`nitro_core_abi.h`)
All C ABI types use **explicitly sized integer types only** (`uint8_t`, `int32_t`, `uint32_t`, `uint64_t`, `float`). Raw C `bool` and platform-dependent `int`/`long` are **prohibited** in all ABI structs and function signatures.

```c
// nitro_core_abi.h — Versioned C ABI (ABI v1.0)
#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define NITRO_CORE_ABI_VERSION_MAJOR 1u
#define NITRO_CORE_ABI_VERSION_MINOR 0u
#define NITRO_CORE_ABI_VERSION ((NITRO_CORE_ABI_VERSION_MAJOR << 16) | NITRO_CORE_ABI_VERSION_MINOR)

typedef struct NitroSession* NitroSessionHandle;

// Explicit Result / Error Codes (int32_t)
typedef enum NitroResult {
    NITRO_OK                        =  0,
    NITRO_ERR_INVALID_ARG           = -1,
    NITRO_ERR_ABI_MISMATCH          = -2,
    NITRO_ERR_STRUCT_SIZE_MISMATCH  = -3,
    NITRO_ERR_OUT_OF_MEMORY         = -4,
    NITRO_ERR_FILE_NOT_FOUND        = -5,
    NITRO_ERR_FIRMWARE_MISSING      = -6,
    NITRO_ERR_FIRMWARE_INVALID      = -7,
    NITRO_ERR_UNSUPPORTED_TITLE     = -8,
    NITRO_ERR_GFX_INIT_FAILED       = -9,
    NITRO_ERR_GFX_DEVICE_LOST       = -10,
    NITRO_ERR_AUDIO_INIT_FAILED     = -11,
    NITRO_ERR_INVALID_STATE         = -12,
    NITRO_ERR_INTERNAL              = -100
} NitroResult;

typedef enum NitroGfxBackend {
    NITRO_GFX_AUTO     = 0,
    NITRO_GFX_VULKAN   = 1,
    NITRO_GFX_D3D12    = 2,
    NITRO_GFX_SOFTWARE = 3
} NitroGfxBackend;

typedef enum NitroCpuBackend {
    NITRO_CPU_AUTO        = 0,
    NITRO_CPU_JIT         = 1,
    NITRO_CPU_INTERPRETER = 2
} NitroCpuBackend;

typedef enum NitroSessionState {
    NITRO_STATE_CREATED  = 0,
    NITRO_STATE_LOADED   = 1,
    NITRO_STATE_RUNNING  = 2,
    NITRO_STATE_PAUSED   = 3,
    NITRO_STATE_STOPPING = 4,
    NITRO_STATE_STOPPED  = 5,
    NITRO_STATE_FAULTED  = 6
} NitroSessionState;

// Every ABI struct begins with struct_size + abi_version for forward/backward validation.
typedef struct NitroSessionConfig {
    uint32_t struct_size;             // Must equal sizeof(NitroSessionConfig)
    uint32_t abi_version;             // Must match NITRO_CORE_ABI_VERSION major
    uint32_t gfx_backend;             // NitroGfxBackend
    uint32_t cpu_backend;             // NitroCpuBackend
    uint32_t enable_validation_layers;// 0 = off, 1 = on (explicit uint32_t, never bool)
    uint32_t enable_rewind;           // 0 = off, 1 = on
    const char* firmware_dir_utf8;    // Caller-owned UTF-8 NUL-terminated path (nullable if not required)
    const char* save_dir_utf8;        // Caller-owned UTF-8 NUL-terminated path
    const char* cache_dir_utf8;       // Caller-owned UTF-8 NUL-terminated path (shaders/AOT)
    const char* config_json_utf8;     // Optional serialized 3-tier setting overrides (UTF-8, nullable)
} NitroSessionConfig;

typedef struct NitroViewportInfo {
    uint32_t struct_size;             // Must equal sizeof(NitroViewportInfo)
    uint32_t abi_version;
    uint64_t hwnd;                    // Windows HWND cast to uint64_t (0 = headless/offscreen test mode)
    uint32_t width;
    uint32_t height;
    float    dpi_scale;
} NitroViewportInfo;

typedef struct NitroTitleInfo {
    uint32_t struct_size;             // Must equal sizeof(NitroTitleInfo)
    uint32_t abi_version;
    char     title_id[64];            // UTF-8 NUL-terminated (e.g., "SLUS-00707")
    char     title_name[256];         // UTF-8 NUL-terminated display title
    char     region[32];              // UTF-8 NUL-terminated ("NTSC-U", "PAL", "NTSC-J", etc.)
    uint64_t content_size_bytes;
    uint32_t disc_number;
    uint32_t disc_count;
    uint32_t flags;                   // Bit 0: encrypted/key-required, Bit 1: homebrew
} NitroTitleInfo;

typedef struct NitroPadState {
    uint32_t struct_size;             // Must equal sizeof(NitroPadState)
    uint32_t abi_version;
    uint64_t buttons_mask;            // Normalized digital button bitfield
    float    left_stick_x;            // [-1.0, +1.0]
    float    left_stick_y;            // [-1.0, +1.0]
    float    right_stick_x;           // [-1.0, +1.0]
    float    right_stick_y;           // [-1.0, +1.0]
    float    left_trigger;            // [0.0, 1.0]
    float    right_trigger;           // [0.0, 1.0]
    float    gyro_xyz[3];             // rad/s (for motion-capable profiles)
    float    accel_xyz[3];            // m/s^2
    uint32_t connected;               // 0 = disconnected, 1 = connected
} NitroPadState;

typedef struct NitroHostCallbacks {
    uint32_t struct_size;             // Must equal sizeof(NitroHostCallbacks)
    uint32_t abi_version;
    void (*on_log)(int32_t level, const char* subsystem_utf8, const char* message_utf8, void* user_data);
    void (*on_perf_stats)(float fps, float frame_time_ms, float speed_pct, void* user_data);
    void (*on_state_changed)(uint32_t new_state, void* user_data);
    void (*on_runtime_error)(int32_t error_code, const char* message_utf8, void* user_data);
    void* user_data;
} NitroHostCallbacks;

// Required Exports on Every NitroCore.<Profile>.dll:
uint32_t Nitro_GetAbiVersion(void);
int32_t  Nitro_GetLastError(NitroSessionHandle s, char* out_buf_utf8, uint32_t buf_capacity); // s may be NULL for create/probe errors
int32_t  Nitro_ProbeTitleMetadata(const char* title_path_utf8, NitroTitleInfo* out_info);
int32_t  Nitro_CreateSession(const NitroSessionConfig* cfg, const NitroViewportInfo* vp,
                             const NitroHostCallbacks* cb, NitroSessionHandle* out_session);
int32_t  Nitro_LoadTitle(NitroSessionHandle s, const char* title_path_utf8);
int32_t  Nitro_Start(NitroSessionHandle s);
int32_t  Nitro_Pause(NitroSessionHandle s, uint32_t paused); // 0 = resume, 1 = pause
int32_t  Nitro_Stop(NitroSessionHandle s);
void     Nitro_DestroySession(NitroSessionHandle s);

// Thread-Safe Runtime Controls:
int32_t  Nitro_ResizeViewport(NitroSessionHandle s, uint32_t width, uint32_t height, float dpi_scale);
int32_t  Nitro_PushInputState(NitroSessionHandle s, uint32_t port, const NitroPadState* state);
int32_t  Nitro_SetRuntimeSetting(NitroSessionHandle s, const char* key_utf8, const char* value_utf8);
int32_t  Nitro_SaveState(NitroSessionHandle s, const char* file_path_utf8);
int32_t  Nitro_LoadState(NitroSessionHandle s, const char* file_path_utf8);

#ifdef __cplusplus
}
#endif
```

**Mandatory ABI Operational Rules:**
1. **String Encoding & Ownership:** All strings are **UTF-8, NUL-terminated**. Input strings are borrowed only for the duration of the call (native code copies any string it needs beyond return). Output strings (`NitroTitleInfo`, `Nitro_GetLastError`) write into caller-allocated fixed buffers—native code never returns heap pointers that C# must free.
2. **Callback Lifetime & Thread Safety:** Callbacks may fire from `EmuThread` or worker threads; C# must marshal them asynchronously (never blocking on UI dispatcher). Native code must **never hold internal mutexes while invoking callbacks** and guarantees **zero callbacks fire after `Nitro_DestroySession()` returns**.
3. **Stop / Destroy Synchronization:** `Nitro_Stop()` transitions state to `NITRO_STATE_STOPPING`, signals `EmuThread` + GPU/audio workers, and **joins all worker threads before returning** (`NITRO_STATE_STOPPED`). `Nitro_DestroySession()` implicitly calls `Nitro_Stop()` if still running, unregisters all VEH ranges via `ProcessExceptionDispatcher`, flushes disk caches, releases swapchains/memory, and frees the session object.
4. **DLL Load / Init Failure Protocol:** If `NativeLibrary.Load()` fails, an export is missing, `Nitro_GetAbiVersion()` major version differs, or `Nitro_CreateSession()` returns non-zero: C# reads `Nitro_GetLastError(NULL, ...)` (if loaded), frees the library immediately via `NativeLibrary.Free()`, leaves the UI responsive, and surfaces a structured error without altering global config.

---

### 2E. Decomposed Phase 3A Milestone Plan (M1–M10 with Acceptance Criteria)
Replaces the monolithic Phase 3A in `09_FINAL_MASTER_ARCHITECTURE.md` with 10 isolated, testable gates:

| Milestone | Scope | Concrete Acceptance Criteria (Pass / Fail Gate) |
| :--- | :--- | :--- |
| **M1 — ABI PoC** | `nitro_core_abi.h` + minimal `NitroCore.Stub.dll` + C# `NativeLibrary` wrapper | C# loads stub DLL, verifies `NITRO_CORE_ABI_VERSION`, round-trips `NitroSessionConfig`/`NitroTitleInfo`/`NitroPadState`, receives `on_log` callback, and verifies `NITRO_ERR_STRUCT_SIZE_MISMATCH` on malformed structs. |
| **M2 — DLL Load/Unload Stress** | Dynamic `LoadLibrary`/`FreeLibrary` lifecycle + error paths | 100 consecutive load → create → destroy → unload cycles show **0 leaked Win32 handles, 0 leaked threads, 0 private-byte growth**, and clean recovery on missing/corrupt DLLs. |
| **M3 — `ConsoleSession` & VEH Isolation** | `ConsoleSession` root + `ProcessExceptionDispatcher` + `EmuThread` state machine | Two concurrent sessions run, pause, stop, and destroy cleanly; VEH routes faults exclusively to the owning session; unloading Session A never faults Session B. |
| **M4 — `Nitro.Memory` Primitives** | `SharedMemorySection`, `VirtualAddressSpace`, `MmioBus`, `be_t`/`le_t` | Unit tests verify `VirtualAlloc2`/`MapViewOfFile3` aliased mirrors (PS1 KUSEG/KSEG0/KSEG1), write-watch dirty-page callbacks, and deterministic unmapping on destruction. |
| **M5 — PS1 R3000A Interpreter** | `Nitro.PS1` CPU interpreter + `CycleEventScheduler` + BIOS loader | Passes open-source PS1 MIPS R3000A CPU & GTE instruction/exception test ROMs with 100% deterministic register traces. |
| **M6 — Software Graphics Output** | `SoftwareFramePresenter` + PS1 `GPU_SW` (GP0/GP1, 1 MB VRAM) → C# `HWND` | Renders PS1 BIOS boot logo and test-ROM frames directly inside Nitro Console's existing C# viewport `HWND` with smooth resize/DPI handling. |
| **M7 — Audio & Input** | `Nitro.Audio` (WASAPI/Null ring buffer) + PS1 SPU + `NitroPadState` / DualShock | Clean 44.1 kHz BIOS chime with zero buffer underruns under normal load; C# controller input navigates PS1 BIOS memory-card/CD menus reliably. |
| **M8 — First PS1 Boot & Game Execution** | CD-ROM controller + 7-ch DMAC + `DiscIO` (`CUE`/`BIN`/`CHD`) | Boots PS1 BIOS into at least 3 representative homebrew/commercial test titles with playable frame pacing, save-state round-trip, and clean session teardown. |
| **M9 — `Nitro.Jit.IR` + `HostCpuCapabilities`** | Linear IR → x86-64 JIT (SSE2 baseline + AVX2 path) + `W^X` `CodeCache` | Bit-identical CPU state vs. M5 interpreter across test ROMs on both `--cpu-tier=sse2` and `--cpu-tier=avx2`; >= 5× CPU throughput speedup over interpreter. |
| **M10 — Hardware-Accelerated `Nitro.Gfx`** | Vulkan & D3D12 RHI + PS1 HW renderer + device-loss recovery + accuracy suite | Passes automated HW-vs-SW golden-frame accuracy tests; survives simulated `DEVICE_LOST` recovery without crashing Nitro Console's C# host. |

---

## 3. Evidence Traceability Matrix (6-Column Engineering Audit)

Every significant architectural decision is now tied to verified repository evidence, exact commits, inspected files/symbols, explicit Nitro adaptation scope, and a required Nitro validation test—separating **upstream existence** from **NitroCore proof**:

| Decision / Claim | Source Evidence | Source Commit | Source File and Symbol | Nitro Adaptation | Validation Test | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. `EmuThread` + 3-Tier `SwitchableSetting` Host Separation** | Lichii separates Qt UI from emulation via `EmuThread` and 3-tier global/per-game `SwitchableSetting`. | `2dada099e81b03c0686a6c0da1da1135a43d3d1b` | `src/lichii/bootmanager.h` (`class EmuThread`); `src/common/settings_setting.h` (`SwitchableSetting`) | Adapt into C# `ConfigService` + native `EmuThread` behind `nitro_core_abi.h` (preserving Nitro's existing C# UI). | M1–M3 ABI & session-lifecycle tests; config restore test on `DestroySession`. | `NEEDS_NITRO_VALIDATION` |
| **2. Zero-Singleton Session Ownership (`ConsoleSession`)** | Dolphin encapsulates per-emulation state inside `Core::System` instead of scattered globals. | `2a1bcd932f370a4f315ea4599426a4bc6c4a5661` | `Source/Core/Core/System.h` (`class System`) | Strict zero-singleton `ConsoleSession` + process-wide `ProcessExceptionDispatcher` for multi-session safety. | M2–M3 100-cycle load/unload leak test + dual-session VEH fault test. | `NEEDS_NITRO_VALIDATION` |
| **3. PS1 Cycle Scheduler, SW GPU & x64 Recompiler** | DuckStation pairs event-driven `TimingEvent`, exact `GPU_SW` software renderer, and `X64Recompiler`. | `db9e9802afde5bc69f81d604e4974e4b25055d81` | `src/core/timing_event.h` (`TimingEvent`); `src/core/gpu_sw.h` (`GPU_SW`); `src/core/cpu_recompiler_x64.h` (`class X64Recompiler`) | Clean-room `CycleEventScheduler`, `SoftwareFramePresenter`, and `Nitro.Jit.IR` (SSE2 + AVX2 tiers). | M5–M10 PS1 CPU/GTE tests, BIOS/game boot, JIT-vs-interpreter parity, HW-vs-SW frame diff. | `NEEDS_NITRO_VALIDATION` |
| **4. PS2 Dedicated `microVU`, MTGS & Software GS Fallback** | PCSX2 uses a specialized `microVU` recompiler, dedicated `MTGS` thread, and `GSRendererSW` fallback. | `65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b` | `pcsx2/x86/microVU.h` (`microVU`); `pcsx2/MTGS.h` (`MTGS`); `pcsx2/GS/Renderers/SW/GSRendererSW.h` (`GSRendererSW`) | Separate `microVU` JIT outside generic IR; `GSRendererSW`-equivalent with SSE2 + AVX2 paths in `Nitro.PS2`. | Phase 3B VU0/VU1 micro-program accuracy suite + GS alpha/DATE HW-vs-SW tests. | `NEEDS_NITRO_VALIDATION` |
| **5. PS3 Decoupled PPU (LLVM) & SPU Pipelines + 128B Reservations** | RPCS3 separates `PPUTranslator` from `spu_recompiler_base` and implements 128B cache-line reservations. | `ffbb3493f8d33e1fbabec40182d5292a3cdc69ef` | `rpcs3/Emu/Cell/PPUTranslator.h` (`PPUTranslator`); `rpcs3/Emu/Cell/SPURecompiler.h` (`spu_recompiler_base`); `rpcs3/Emu/Memory/vm_reservation.h` (`reservation_acquire`, `reservation_update`) | Independent PPU AOT + 6× SPU JIT pipelines; parameterized `ExclusiveMonitorFramework` (not fixed 128B globally). | Phase 3D multi-thread reservation stress test (`SPU_EVENT_LR`) + PPU/SPU sync tests. | `NEEDS_NITRO_VALIDATION` |
| **6. PSP Linear IR Interpreter, Thin RHI & HLE Kernel** | PPSSPP uses linear `IRInst` interpreter/JIT, lightweight MIT `DrawContext` RHI, and NID `HLEFunction` kernel. | `50d1ddced94712bf6d2819c9be2a027bdb86a6c2` | `Core/MIPS/IR/IRInterpreter.h` (`struct IRInst`); `Common/GPU/thin3d.h` (`DrawContext`); `Core/HLE/HLE.h` (`HLEFunction`) | Adopt linear IR pattern for `Nitro.Jit.IR`; thin capability-gated `Nitro.Gfx` RHI; clean-room HLE kernel. | Phase 3B PSP VFPU/Allegrex tests + GE HW-vs-SW rendering parity. | `NEEDS_NITRO_VALIDATION` |
| **7. GC/Wii Hybrid UberShaders & PowerPC JIT** | Dolphin mitigates shader stutter with `UberShaderCommon` and compiles Gekko/Broadway via `Jit64`. | `2a1bcd932f370a4f315ea4599426a4bc6c4a5661` | `Source/Core/VideoCommon/UberShaderCommon.h` (`UberShader`); `Source/Core/Core/PowerPC/Jit64/Jit.h` (`class Jit64`) | Opt-in `AsyncPipelineCompiler` + UberShader fallback inside `Nitro.GCWii` (not forced onto all consoles). | Phase 3C frame-time stutter benchmark + TEV 16-stage accuracy suite. | `NEEDS_NITRO_VALIDATION` |
| **8. Original Xbox Virtualization (`MSHV` vs. `WHPX`) & NV2A** | xemu's `accel/meson.build` builds `mshv`, `kvm`, `hvf`, `tcg`, `xen` (no `accel/whpx/`); GPU modeled via `NV2AState`. | `fdffc507c77e8bb41431798aef0e628ce23bfa1f` | `accel/meson.build` (`mshv`, `kvm`, `hvf`, `tcg`); `hw/xbox/nv2a/nv2a.c` (`NV2AState`) | Do NOT assume WHPX works out of the box; evaluate x86 Interpreter vs. x86-32 JIT vs. `WHPX`/`MSHV`. | **Pre-Implementation Spike 1:** Cromwell + `nxdk` VM-exit & frame-time benchmark. | `UNPROVEN_SPIKE_REQUIRED` |
| **9. Xbox 360 SSA HIR & Direct Binary DXBC/SPIR-V** | Xenia compiles Xenon PPC64 via `HIRBuilder` and translates Xenos shaders directly via `DxbcShaderTranslator`/`SpirvShaderTranslator`. | `95a5c3ee250f80c3b9d139658649d9ffb6db3eec` | `src/xenia/cpu/hir/hir_builder.h` (`HIRBuilder`); `src/xenia/gpu/dxbc_shader_translator.h` (`DxbcShaderTranslator`); `src/xenia/gpu/spirv_shader_translator.h` (`SpirvShaderTranslator`) | Clean-room `Nitro.Jit.HIR` + capability-gated ROV/interlock EDRAM with mandatory Native Render-Target fallback. | **Pre-Implementation Spike 2:** ROV/interlock vs. Native RT EDRAM benchmark across NVIDIA/AMD/Intel. | `UNPROVEN_SPIKE_REQUIRED` |
| **10. Switch 1 vs. Switch 2 Hardware Separation** | Lichii explicitly separates Switch 1 (cores `0..3`) from Switch 2 (cores `0..5`) and notes `TuringMacroJit` targets `TU104/GA10x MME`. | `2dada099e81b03c0686a6c0da1da1135a43d3d1b` | `src/core/hardware_properties.h` (`NUM_CPU_CORES`); `src/video_core/macro_turing_jit.h` (`class TuringMacroJit`, `TU104/GA10x MME`) | Strictly isolate `Nitro.Switch` (4-core Tegra X1 Maxwell GM20B) from future experimental `Nitro.Switch2`. | Phase 3D `libnx` homebrew boot verifying 4-core affinity (`0..3`) and Maxwell MME only. | `VERIFIED_SEPARATION` |

---

## 4. Repository Structure & Hygiene Recommendation

To eliminate duplicate maintenance between root-level REA folders and `NITRO_CONSOLE_PHASE1_COMPLETE_REA/`:
- **Consolidate Phase 1 REA reports** into a single canonical directory (`docs/phase1_rea/<repo>/`) and remove the duplicate root-level copies so only one source of truth exists.
- **Organize Phase 2 & 2.1 specs** under `docs/phase2_architecture/` with this Phase 2.1 Engineering Review as the governing delta over the 9 baseline files.
- **Sign-Off Gate:** Once you approve these Phase 2.1 resolutions, update the affected sections of `02`, `03`, `04`, `05`, `07`, `08`, and `09`, freeze **Baseline v2.1**, and begin **Milestone M1 (C# ↔ C++ ABI Proof of Concept)**.
