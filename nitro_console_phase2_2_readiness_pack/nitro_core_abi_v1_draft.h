#ifndef NITRO_CORE_ABI_V1_DRAFT_H
#define NITRO_CORE_ABI_V1_DRAFT_H

/*
 * Nitro Console ABI v1 — DRAFT FOR REVIEW, NOT YET RATIFIED.
 * Supported target: Windows x64, C ABI, __cdecl, pack-8 structures.
 * Compile the same header as both C and C++ during M1.
 */

#include <stdint.h>

#if !defined(_WIN32) || !defined(_WIN64)
#error "Nitro Console ABI v1 draft currently supports Windows x64 only."
#endif

#if defined(_MSC_VER) && !defined(_M_X64)
#error "Build Nitro Console ABI v1 with the MSVC x64 target."
#endif

#if defined(NITRO_CORE_BUILD)
#define NITRO_API __declspec(dllexport)
#else
#define NITRO_API __declspec(dllimport)
#endif

#define NITRO_CALL __cdecl

#define NITRO_ABI_MAJOR 1u
#define NITRO_ABI_MINOR 0u
#define NITRO_ABI_VERSION \
    ((((uint32_t)NITRO_ABI_MAJOR) << 16) | ((uint32_t)NITRO_ABI_MINOR))

#define NITRO_NULL_SESSION ((uint64_t)0)

/* NitroResult is always a signed 32-bit value. */
typedef int32_t NitroResult;
typedef uint64_t NitroSessionHandle;

#define NITRO_OK                       ((NitroResult)0)
#define NITRO_ERROR_INVALID_ARGUMENT   ((NitroResult)1)
#define NITRO_ERROR_ABI_MISMATCH       ((NitroResult)2)
#define NITRO_ERROR_BUFFER_TOO_SMALL   ((NitroResult)3)
#define NITRO_ERROR_INVALID_HANDLE     ((NitroResult)4)
#define NITRO_ERROR_INVALID_STATE      ((NitroResult)5)
#define NITRO_ERROR_NOT_SUPPORTED      ((NitroResult)6)
#define NITRO_ERROR_IO                 ((NitroResult)7)
#define NITRO_ERROR_BUSY               ((NitroResult)8)
#define NITRO_ERROR_INTERNAL           ((NitroResult)9)

#define NITRO_SESSION_CREATED          0u
#define NITRO_SESSION_TITLE_LOADED     1u
#define NITRO_SESSION_RUNNING          2u
#define NITRO_SESSION_PAUSED           3u
#define NITRO_SESSION_STOPPING         4u
#define NITRO_SESSION_STOPPED          5u

#define NITRO_PAUSE_RESUME             0u
#define NITRO_PAUSE_PAUSE              1u

#define NITRO_TITLE_MEDIA_UNKNOWN      0u
#define NITRO_TITLE_MEDIA_DISC         1u
#define NITRO_TITLE_MEDIA_EXECUTABLE   2u
#define NITRO_TITLE_MEDIA_HOMEBREW     3u

#if defined(__cplusplus)
extern "C" {
#endif

typedef void (NITRO_CALL *NitroLogCallback)(
    NitroSessionHandle session,
    int32_t level,
    const char* subsystem_utf8,
    const char* message_utf8,
    void* user_data);

typedef void (NITRO_CALL *NitroPerfStatsCallback)(
    NitroSessionHandle session,
    float fps,
    float frame_time_ms,
    float speed_percent,
    void* user_data);

typedef void (NITRO_CALL *NitroRuntimeErrorCallback)(
    NitroSessionHandle session,
    NitroResult error,
    const char* message_utf8,
    void* user_data);

typedef void (NITRO_CALL *NitroStateChangedCallback)(
    NitroSessionHandle session,
    uint32_t new_state,
    void* user_data);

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

/* Packed version: high 16 bits = major; low 16 bits = minor. */
NITRO_API uint32_t NITRO_CALL Nitro_GetAbiVersion(void);

/*
 * Reads the most recent error for this session. If session is NITRO_NULL_SESSION,
 * reads the calling thread's last create/probe/API error. Message byte counts
 * include the terminating NUL. If capacity is nonzero, output is always NUL-terminated.
 */
NITRO_API NitroResult NITRO_CALL Nitro_GetLastError(
    NitroSessionHandle session,
    NitroResult* out_error,
    char* message_utf8,
    uint32_t message_capacity,
    uint32_t* out_required_bytes);

/* Stateless metadata probe; does not create a ConsoleSession or initialize hardware. */
NITRO_API NitroResult NITRO_CALL Nitro_ProbeTitleMetadata(
    const char* title_path_utf8,
    NitroTitleInfo* out_info,
    char* title_name_utf8,
    uint32_t title_name_capacity,
    uint32_t* out_title_name_required_bytes);

/* On every failure, *out_session is set to NITRO_NULL_SESSION before returning. */
NITRO_API NitroResult NITRO_CALL Nitro_CreateSession(
    const NitroSessionConfig* config,
    const NitroViewportInfo* viewport,
    const NitroHostCallbacks* callbacks,
    NitroSessionHandle* out_session);

NITRO_API NitroResult NITRO_CALL Nitro_LoadTitle(
    NitroSessionHandle session,
    const char* title_path_utf8);
NITRO_API NitroResult NITRO_CALL Nitro_Start(NitroSessionHandle session);
NITRO_API NitroResult NITRO_CALL Nitro_Pause(
    NitroSessionHandle session,
    uint32_t paused);
NITRO_API NitroResult NITRO_CALL Nitro_Stop(NitroSessionHandle session);
NITRO_API NitroResult NITRO_CALL Nitro_DestroySession(NitroSessionHandle session);

NITRO_API NitroResult NITRO_CALL Nitro_ResizeViewport(
    NitroSessionHandle session,
    uint32_t width,
    uint32_t height,
    float dpi_scale);
NITRO_API NitroResult NITRO_CALL Nitro_PushInputState(
    NitroSessionHandle session,
    uint32_t port,
    const NitroPadState* state);
NITRO_API NitroResult NITRO_CALL Nitro_SetRuntimeSetting(
    NitroSessionHandle session,
    const char* key_utf8,
    const char* value_utf8);
NITRO_API NitroResult NITRO_CALL Nitro_SaveState(
    NitroSessionHandle session,
    const char* file_path_utf8);
NITRO_API NitroResult NITRO_CALL Nitro_LoadState(
    NitroSessionHandle session,
    const char* file_path_utf8);

#if defined(__cplusplus)
} /* extern "C" */
#endif

#endif /* NITRO_CORE_ABI_V1_DRAFT_H */
