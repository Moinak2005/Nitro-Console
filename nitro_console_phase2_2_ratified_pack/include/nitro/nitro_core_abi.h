#ifndef NITRO_CORE_ABI_H
#define NITRO_CORE_ABI_H

/*
 * Nitro Console public host ABI v1.0.
 * Sole owner/exporter: NitroHostRuntime.dll (one instance per process).
 * Target: Windows x64, C ABI, __cdecl, pack-8 structures.
 * This is a contract draft for M1 implementation and MSVC/.NET validation.
 */
#include <stdint.h>

#if !defined(_WIN32) || !defined(_WIN64)
#error "Nitro Console public ABI v1 currently supports Windows x64 only."
#endif
#if defined(_MSC_VER) && !defined(_M_X64)
#error "Build Nitro Console public ABI v1 with the MSVC x64 target."
#endif

#if defined(NITRO_HOST_RUNTIME_BUILD)
#define NITRO_API __declspec(dllexport)
#else
#define NITRO_API __declspec(dllimport)
#endif
#define NITRO_CALL __cdecl

#define NITRO_ABI_MAJOR 1u
#define NITRO_ABI_MINOR 0u
#define NITRO_ABI_VERSION ((((uint32_t)NITRO_ABI_MAJOR) << 16) | (uint32_t)NITRO_ABI_MINOR)
#define NITRO_NULL_SESSION ((uint64_t)0)

typedef int32_t NitroResult;
typedef uint64_t NitroSessionHandle;

enum {
    NITRO_OK = 0,
    NITRO_ERROR_INVALID_ARGUMENT = 1,
    NITRO_ERROR_ABI_MISMATCH = 2,
    NITRO_ERROR_BUFFER_TOO_SMALL = 3,
    NITRO_ERROR_INVALID_HANDLE = 4,
    NITRO_ERROR_INVALID_STATE = 5,
    NITRO_ERROR_NOT_SUPPORTED = 6,
    NITRO_ERROR_IO = 7,
    NITRO_ERROR_BUSY = 8,
    NITRO_ERROR_INTERNAL = 9
};

enum {
    NITRO_SESSION_CREATED = 0,
    NITRO_SESSION_TITLE_LOADED = 1,
    NITRO_SESSION_RUNNING = 2,
    NITRO_SESSION_PAUSED = 3,
    NITRO_SESSION_STOPPING = 4,
    NITRO_SESSION_STOPPED = 5
};
enum { NITRO_PAUSE_RESUME = 0, NITRO_PAUSE_PAUSE = 1 };
enum {
    NITRO_TITLE_MEDIA_UNKNOWN = 0,
    NITRO_TITLE_MEDIA_DISC = 1,
    NITRO_TITLE_MEDIA_EXECUTABLE = 2,
    NITRO_TITLE_MEDIA_HOMEBREW = 3
};

typedef void (NITRO_CALL *NitroLogCallback)(NitroSessionHandle, int32_t,
    const char*, const char*, void*);
typedef void (NITRO_CALL *NitroPerfStatsCallback)(NitroSessionHandle,
    float, float, float, void*);
typedef void (NITRO_CALL *NitroRuntimeErrorCallback)(NitroSessionHandle,
    NitroResult, const char*, void*);
typedef void (NITRO_CALL *NitroStateChangedCallback)(NitroSessionHandle,
    uint32_t, void*);

#pragma pack(push, 8)
typedef struct NitroSessionConfig {
    uint32_t struct_size;
    uint32_t abi_version;
    uint32_t flags;
    uint32_t accuracy_mode;
    uint32_t renderer_preference;
    uint32_t audio_backend;
    uint32_t reserved[8];
} NitroSessionConfig;

typedef struct NitroViewportInfo {
    uint32_t struct_size;
    uint32_t abi_version;
    void* hwnd;                 /* Borrowed HWND; host retains ownership. */
    uint32_t width;
    uint32_t height;
    float dpi_scale;
    uint32_t flags;
    uint32_t reserved[4];
} NitroViewportInfo;

typedef struct NitroTitleInfo {
    uint32_t struct_size;
    uint32_t abi_version;
    uint32_t media_type;
    uint32_t flags;
    uint64_t title_id;
    uint32_t reserved[4];
} NitroTitleInfo;

typedef struct NitroPadState {
    uint32_t struct_size;
    uint32_t abi_version;
    uint32_t buttons;
    float left_x;
    float left_y;
    float right_x;
    float right_y;
    uint8_t left_trigger;
    uint8_t right_trigger;
    uint8_t connected;
    uint8_t reserved0;
    uint32_t reserved[4];
} NitroPadState;

typedef struct NitroHostCallbacks {
    uint32_t struct_size;
    uint32_t abi_version;
    void* user_data;
    NitroLogCallback on_log;
    NitroPerfStatsCallback on_perf_stats;
    NitroRuntimeErrorCallback on_runtime_error;
    NitroStateChangedCallback on_state_changed;
    uint64_t reserved[4];
} NitroHostCallbacks;
#pragma pack(pop)

#if defined(__cplusplus)
extern "C" {
#endif

/* Call exactly once after NativeLibrary.Load and before stateful exports. Do not initialize in DllMain. */
NITRO_API uint32_t NITRO_CALL Nitro_GetAbiVersion(void);
NITRO_API NitroResult NITRO_CALL Nitro_Initialize(void);
/* Returns BUSY while sessions/profile calls/readers remain. Call before FreeLibrary. */
NITRO_API NitroResult NITRO_CALL Nitro_Shutdown(void); /* BUSY until all sessions/modules/readers are quiescent. */

/*
 * Error is read from the calling native thread's slot. session==0 selects the
 * thread-local host/global slot. Async worker errors are delivered by callback.
 * Required byte counts include NUL. If capacity>0, output is NUL-terminated.
 */
NITRO_API NitroResult NITRO_CALL Nitro_GetLastError(
    NitroSessionHandle session, NitroResult* out_error,
    char* message_utf8, uint32_t message_capacity,
    uint32_t* out_required_bytes);

/* profile_id_utf8 is a stable ID such as "Nitro.PS1". Probe does not create a session. */
NITRO_API NitroResult NITRO_CALL Nitro_ProbeTitleMetadata(
    const char* profile_id_utf8, const char* title_path_utf8,
    NitroTitleInfo* out_info, char* title_name_utf8,
    uint32_t title_name_capacity, uint32_t* out_title_name_required_bytes);

/* On every failure, *out_session is set to zero before returning. */
NITRO_API NitroResult NITRO_CALL Nitro_CreateSession(
    const char* profile_id_utf8,
    const NitroSessionConfig* config,
    const NitroViewportInfo* viewport,
    const NitroHostCallbacks* callbacks,
    NitroSessionHandle* out_session);

NITRO_API NitroResult NITRO_CALL Nitro_LoadTitle(NitroSessionHandle, const char* title_path_utf8);
NITRO_API NitroResult NITRO_CALL Nitro_Start(NitroSessionHandle);
NITRO_API NitroResult NITRO_CALL Nitro_Pause(NitroSessionHandle, uint32_t paused);
NITRO_API NitroResult NITRO_CALL Nitro_Stop(NitroSessionHandle);

/*
 * Success invalidates the handle, joins workers, quiesces in-flight API/fault
 * readers and callbacks, and guarantees no profile code can be entered for the
 * session after return. Only then may the runtime release that session's module
 * reference. A stale handle returns NITRO_ERROR_INVALID_HANDLE.
 */
NITRO_API NitroResult NITRO_CALL Nitro_DestroySession(NitroSessionHandle);

/* Validate then enqueue ordered per-session commands. */
NITRO_API NitroResult NITRO_CALL Nitro_ResizeViewport(
    NitroSessionHandle, uint32_t width, uint32_t height, float dpi_scale);
NITRO_API NitroResult NITRO_CALL Nitro_PushInputState(
    NitroSessionHandle, uint32_t port, const NitroPadState* state);
NITRO_API NitroResult NITRO_CALL Nitro_SetRuntimeSetting(
    NitroSessionHandle, const char* key_utf8, const char* value_utf8);
/* ABI v1: synchronous serialized operations; caller must not be the UI thread. */
NITRO_API NitroResult NITRO_CALL Nitro_SaveState(NitroSessionHandle, const char* file_path_utf8);
NITRO_API NitroResult NITRO_CALL Nitro_LoadState(NitroSessionHandle, const char* file_path_utf8);

#if defined(__cplusplus)
} /* extern "C" */
#endif
#endif /* NITRO_CORE_ABI_H */
