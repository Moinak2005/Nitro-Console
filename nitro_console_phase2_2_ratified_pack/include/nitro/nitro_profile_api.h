#ifndef NITRO_PROFILE_API_H
#define NITRO_PROFILE_API_H

/*
 * Internal profile-plugin ABI v1.0.
 * This is NOT the public C# host ABI. NitroHostRuntime.dll is the only owner
 * of the public exports, session handles, module reference counts and process
 * exception dispatcher. A profile DLL exports only NitroProfile_QueryApi.
 */

#include <stdint.h>
#include "nitro_core_abi.h"

#if defined(NITRO_PROFILE_BUILD)
#define NITRO_PROFILE_EXPORT __declspec(dllexport)
#else
#define NITRO_PROFILE_EXPORT __declspec(dllimport)
#endif

#define NITRO_PROFILE_CALL __cdecl
#define NITRO_PROFILE_ABI_MAJOR 1u
#define NITRO_PROFILE_ABI_MINOR 0u
#define NITRO_PROFILE_ABI_VERSION \
    ((((uint32_t)NITRO_PROFILE_ABI_MAJOR) << 16) | ((uint32_t)NITRO_PROFILE_ABI_MINOR))

typedef void* NitroProfileSessionContext;

#if defined(__cplusplus)
extern "C" {
#endif

#pragma pack(push, 8)
typedef struct NitroProfileApiV1 {
    uint32_t struct_size;
    uint32_t abi_version;

    /* Stable ASCII/UTF-8 profile identifier, e.g. "Nitro.PS1". */
    const char* profile_id_utf8;

    NitroResult (NITRO_PROFILE_CALL *probe_title_metadata)(
        const char* title_path_utf8,
        NitroTitleInfo* out_info,
        char* title_name_utf8,
        uint32_t title_name_capacity,
        uint32_t* out_title_name_required_bytes);

    NitroResult (NITRO_PROFILE_CALL *create_session)(
        const NitroSessionConfig* config,
        const NitroViewportInfo* viewport,
        const NitroHostCallbacks* callbacks,
        NitroProfileSessionContext* out_context);

    NitroResult (NITRO_PROFILE_CALL *load_title)(
        NitroProfileSessionContext context,
        const char* title_path_utf8);
    NitroResult (NITRO_PROFILE_CALL *start)(NitroProfileSessionContext context);
    NitroResult (NITRO_PROFILE_CALL *pause)(NitroProfileSessionContext context, uint32_t paused);
    NitroResult (NITRO_PROFILE_CALL *stop)(NitroProfileSessionContext context);
    NitroResult (NITRO_PROFILE_CALL *destroy_session)(NitroProfileSessionContext context);

    NitroResult (NITRO_PROFILE_CALL *resize_viewport)(
        NitroProfileSessionContext context,
        uint32_t width,
        uint32_t height,
        float dpi_scale);
    NitroResult (NITRO_PROFILE_CALL *push_input_state)(
        NitroProfileSessionContext context,
        uint32_t port,
        const NitroPadState* state);
    NitroResult (NITRO_PROFILE_CALL *set_runtime_setting)(
        NitroProfileSessionContext context,
        const char* key_utf8,
        const char* value_utf8);
    NitroResult (NITRO_PROFILE_CALL *save_state)(
        NitroProfileSessionContext context,
        const char* file_path_utf8);
    NitroResult (NITRO_PROFILE_CALL *load_state)(
        NitroProfileSessionContext context,
        const char* file_path_utf8);

    uint64_t reserved[8];
} NitroProfileApiV1;
#pragma pack(pop)

/*
 * The plugin exports this single discovery symbol. Caller initializes struct_size
 * and abi_version. Implementations reject undersized prefixes, accept larger
 * append-only tables, and never write beyond the caller-provided struct_size.
 * The profile_id_utf8 pointer returned in the table remains valid until unload.
 */
NITRO_PROFILE_EXPORT NitroResult NITRO_PROFILE_CALL NitroProfile_QueryApi(
    uint32_t requested_abi_version,
    NitroProfileApiV1* out_api);

#if defined(__cplusplus)
} /* extern "C" */
#endif

#endif /* NITRO_PROFILE_API_H */
