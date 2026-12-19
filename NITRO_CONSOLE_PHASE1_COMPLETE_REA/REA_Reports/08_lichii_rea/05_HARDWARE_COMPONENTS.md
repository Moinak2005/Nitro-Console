# 05 — Hardware Devices, Horizon OS HLE & Boot Architecture (Lichii / Nintendo Switch)

## 1. Capability-Based Horizon OS HLE Microkernel (`src/core/hle/kernel/`)

Like RPCS3, PPSSPP, and Xenia, Lichii replaces Nintendo Switch's proprietary OS kernel (**Horizon OS**) with a clean C++ **HLE Microkernel** servicing ARMv8 `SVC` (Supervisor Call) instructions directly:

### Core Horizon Kernel Objects (`src/core/hle/kernel/`)
- **Handle & Capability System:** `KHandleTable`, `KAutoObject`, `KCapabilities`, `KClassToken`.
- **Process & Scheduling:** `KProcess`, `KThread`, `GlobalSchedulerContext`, `KAffinityMask`, `KAddressArbiter` (Horizon's futex primitive backing userland mutexes/condvars), `KConditionVariable`, `KEvent`.
- **Memory & IPC Primitives:** `KPageTable`, `KCodeMemory`, `KDeviceAddressSpace` (IOMMU mappings for GPU/NVDEC), `KClientPort`, `KClientSession`, `KSharedMemory`.

---

## 2. Modular CMIF IPC Services (`src/core/hle/service/`)

On Nintendo Switch, userland games never touch hardware registers directly—every hardware interaction is a **CMIF (Common Message Interface Format)** IPC message (`cmif_serialization.h`, `hle_ipc.h`) sent via `svcSendSyncRequest` to named system services:

| Horizon Service | Verified Source Dir (`src/core/hle/service/`) | Hardware / OS Responsibility |
| :--- | :--- | :--- |
| **`nvdrv` / `vi`** | `nvdrv/` (via `service/`), `vi/` | Allocates GPU channels (`GPFIFO`), maps 40-bit GMMU memory, submits Maxwell push-buffers, presents swapchain layers (VSync) |
| **`audio` (`audren`, `audout`, `audin`)** | `audio/`, `src/audio_core/` | Drives Switch's ADSP `AudioRenderer` command lists, mixes voices/effects, and decodes Opus streams |
| **`hid` & `btdrv`** | `hid/`, `btdrv/`, `src/hid_core/` | Joy-Con / Pro Controller / Handheld / Touchscreen / Gyroscope / HD Rumble (`hid_core`) |
| **`filesystem` & `ncm`** | `filesystem/`, `ncm/`, `src/core/file_sys/` | Virtual `RomFS`, `SaveData`, `SDMC`, `NAND`, `NSP`/`XCI`/`NCA`/`NSO` containers |
| **`am` & `apm`** | `am/`, `apm/` | Applet lifecycle (focus, docked vs. handheld mode, performance mode clocks) |
| **`acc`, `es`, `ldn`, `nfc`, `mii`** | `acc/`, `es/`, `ldn/`, `nfc/`, `mii/` | User profiles, local wireless multiplayer (`ldn`), Amiibo NFC, Mii data |

---

## 3. Audio Core — ADSP & Opus (`src/audio_core/`)

- **ADSP (`src/audio_core/adsp/`):** Emulates Switch's Audio DSP processing `AudioRenderer` update command lists (ADPCM/PCM voices, biquad filters, delay/reverb/aux effects, mix buffers) via `audio_render_manager.{h,cpp}`.
- **Hardware Opus (`src/audio_core/opus/`):** Decodes Switch's native Opus audio streams (`FindOpus.cmake` / `libopus`).
- **Sinks (`src/audio_core/sink/`):** Outputs 48 kHz stereo/5.1 PCM via **Cubeb**, **SDL2**, **Oboe** (Android), or **Null**.

---

## 4. Boot Sequence & User-Supplied Keys / Firmware (`src/core/loader/`, `src/core/file_sys/`, `src/core/crypto/`)

1. **Zero Bundled Keys or Firmware:** Lichii ships **zero Nintendo encryption keys or firmware files**. Users legitimately supply their own dumped console keys (`prod.keys`) and optional system firmware archives (for shared system fonts, Mii assets, and time-zone data).
2. **Game Boot Flow (`src/core/loader/`):**
   - Parses `NSO` / `NRO` (homebrew) or user-dumped `NSP` / `XCI` (`NCA` partitions + `NPDM` capability metadata).
   - Maps `rtld`, `main`, and `subsdk*` NSO segments into the 39-bit CPU virtual space (`KCodeMemory`), pre-compiles mapped AArch64 modules on x64 (`2dada099`), mounts `RomFS` and `SaveData`, spawns the main `KThread`, and begins executing ARMv8-A code.
3. **Legal Boundary for Nitro Console:** Never bundle Nintendo cryptographic keys or firmware; load legally user-dumped homebrew (`NRO`/`NSO`) and user-owned decrypted/user-keyed content via clean user-supplied key/firmware interfaces.
