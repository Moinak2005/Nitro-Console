# 07 — Native Host Integration Design (C# / .NET ↔ C++20)

**Purpose:** Define the stable, versioned **C ABI (`IConsoleCore`)**, viewport `HWND` integration, `EmuThread` isolation, and headless application services connecting Nitro Console's **existing C#/.NET Windows application** to native C++20 console profile DLLs.

---

## 1. Host–Core Architectural Contract (`ADAPTABLE`)

Nitro Console's existing UI, game library, and console selector remain untouched in C#/.NET. All native interaction crosses **one thin, versioned C ABI** (`nitro_core_abi.h`):

1. **Dynamic On-Demand DLL Loading:**
   - *Only the selected console profile DLL is loaded into memory during an emulation session. Other profile DLLs remain installed but unloaded.*
   - C# loads `NitroCore.<Console>.dll` via `NativeLibrary.Load()`, binds function pointers once, creates a `NitroSessionHandle`, and calls `NativeLibrary.Free()` after `Nitro_DestroySession()` completes.
2. **Thread Isolation (`EmuThread` vs. UI Thread):**
   - Emulation **never** executes on the C#/.NET UI dispatcher thread.
   - `Nitro_Start()` spawns a dedicated native `EmuThread` (plus any profile-owned GPU/SPU/Audio worker threads).
   - Host callbacks (`OnLog`, `OnPerfStats`, `OnError`, `OnStateChanged`) marshal asynchronously back to the UI via lock-free queues—preventing UI freezes and deadlocks.
3. **Viewport `HWND` Presentation (Lichii `EmuWindow` Pattern):**
   - The existing Nitro Console game viewport provides its native Windows `HWND` (and resize notifications `Nitro_ResizeViewport(handle, width, height, dpi)`) to `Nitro.Gfx`, which creates the Vulkan or D3D12 swapchain directly on that child window handle.

---

## 2. Stable `IConsoleCore` C ABI Surface (`NEW_IMPLEMENTATION`)

```c
// nitro_core_abi.h — Versioned C ABI (ABI v1)
#define NITRO_CORE_ABI_VERSION 1

typedef struct NitroSession* NitroSessionHandle;

typedef struct NitroViewportInfo {
    void*    hwnd;              // Native Windows HWND from existing Nitro UI
    uint32_t width;
    uint32_t height;
    float    dpi_scale;
} NitroViewportInfo;

typedef struct NitroHostCallbacks {
    void (*on_log)(int level, const char* subsystem, const char* message, void* user_data);
    void (*on_perf_stats)(float fps, float frame_time_ms, float speed_pct, void* user_data);
    void (*on_runtime_error)(int error_code, const char* message, void* user_data);
    void* user_data;
} NitroHostCallbacks;

// Exported by every NitroCore.<Profile>.dll:
uint32_t           Nitro_GetAbiVersion(void);
int32_t            Nitro_ProbeTitleMetadata(const char* title_path, NitroTitleInfo* out_info); // Stateless, no hardware init
NitroSessionHandle Nitro_CreateSession(const NitroSessionConfig* cfg, const NitroViewportInfo* vp, const NitroHostCallbacks* cb);
int32_t            Nitro_LoadTitle(NitroSessionHandle s, const char* title_path);
int32_t            Nitro_Start(NitroSessionHandle s);
int32_t            Nitro_Pause(NitroSessionHandle s, uint32_t paused);
int32_t            Nitro_Stop(NitroSessionHandle s);
void               Nitro_DestroySession(NitroSessionHandle s);

// Runtime Controls (Thread-Safe):
int32_t            Nitro_ResizeViewport(NitroSessionHandle s, uint32_t width, uint32_t height, float dpi);
int32_t            Nitro_PushInputState(NitroSessionHandle s, uint32_t port, const NitroPadState* state);
int32_t            Nitro_SetRuntimeSetting(NitroSessionHandle s, const char* key, const char* value);
int32_t            Nitro_SaveState(NitroSessionHandle s, const char* file_path);
int32_t            Nitro_LoadState(NitroSessionHandle s, const char* file_path);
```

---

## 3. Headless Application Services in C# / .NET (Extracted from Lichii `frontend_common`)

1. **`ConfigService` (3-Tier `SwitchableSetting` Schema):**
   - `GlobalConfig` → `PerConsoleConfig` / `PerGameConfig` → `InputProfile`.
   - Serializes cleanly to JSON/INI under `%AppData%\NitroConsole\config\`; validates `runtime_modifiable` before calling `Nitro_SetRuntimeSetting()`, and automatically restores global settings on `Nitro_DestroySession()`.
2. **`FirmwareManager`:**
   - Validates user-supplied BIOS/firmware paths (SHA-256 verification against known format signatures without bundling any proprietary files) and displays clear per-console readiness status in Nitro Console's existing UI.
3. **`ContentManager` & `ModManager`:**
   - Calls stateless `Nitro_ProbeTitleMetadata()` to populate Nitro's existing game library cache without spinning up emulation cores, and mounts per-title texture packs, cheats, and patches into isolated `%AppData%\NitroConsole\<console>\` directories.

---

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
