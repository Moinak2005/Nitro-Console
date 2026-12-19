# 05 — Hardware Components, HLE Kernel & Boot Architecture (PPSSPP / PlayStation Portable)

## 1. Zero-BIOS HLE Kernel Architecture (`Core/HLE/`)

Unlike PS1 (BIOS ROM), PS2 (BIOS ROM), and PS3 (user-supplied `PS3UPDAT.PUP` + `.sprx`), **PPSSPP boots commercial PSP games with zero proprietary Sony firmware files.** Every system library and kernel service is cleanly reimplemented in C++ inside `Core/HLE/`.

### NID-Based Syscall Dispatch (`Core/HLE/HLE.{h,cpp}`, `HLETables.{h,cpp}`)
- PSP executables (`EBOOT.PBP`, `.prx`) import OS functions by **32-bit NIDs** (the least-significant 32 bits of a SHA-1 hash of the function name), grouped by module name (e.g., `ThreadManForUser`, `sceGe_user`, `sceDisplay`, `sceCtrl`, `IoFileMgrForUser`).
- During module loading (`sceKernelModule.cpp`), PPSSPP resolves each imported stub to a `syscall` opcode encoding the `(module_index, func_index)` into `HLEFunction` (`struct HLEFunction { u32 ID; HLEFunc func; const char *name; ... }`).
- Flags (`HLE_NOT_IN_INTERRUPT`, `HLE_NOT_DISPATCH_SUSPENDED`, `HLE_CLEAR_STACK_BYTES`, `HLE_KERNEL_SYSCALL`) enforce exact PSP kernel calling rules.

### Core HLE Kernel Subsystems (`Core/HLE/`)

| Subsystem | Verified Source Files | Responsibility |
| :--- | :--- | :--- |
| **Threading & Scheduling** | `sceKernelThread.{h,cpp}`, `PSPThreadContext.h`, `ThreadQueueList.h` | Priority-based cooperative/preemptive guest thread scheduler, context switching inside `MIPSState`, wait queues |
| **Synchronization** | `sceKernelSemaphore.*`, `sceKernelMutex.*`, `sceKernelEventFlag.*`, `sceKernelMbx.*`, `sceKernelMsgPipe.*` | Semaphores, recursive/LW mutexes, event flags, mailboxes, message pipes |
| **Timers & Alarms** | `sceKernelTime.*`, `sceKernelAlarm.*`, `sceKernelVTimer.*` | Microsecond system clock, one-shot alarms, virtual timers scheduled on `CoreTiming` |
| **Interrupts** | `sceKernelInterrupt.{h,cpp}` | Sub-interrupt handlers (VBlank, GE signal/finish, UMD, Audio, DMAC) |
| **Memory & Modules** | `sceKernelMemory.*`, `sceKernelHeap.*`, `sceKernelModule.*` | Partition/block allocators (24 MB / 56 MB user partition), ELF/PRX loading & relocation |
| **Graphics & Display** | `sceGe.{h,cpp}`, `sceDisplay.{h,cpp}` | Enqueues GE display lists, syncs `sceGeDrawSync`, drives 60 Hz VBlank & framebuffer flip |
| **Filesystem & UMD** | `sceIo.{h,cpp}`, `sceUmd.{h,cpp}`, `Core/HW/AsyncIOManager.*`, `MemoryStick.*` | Virtual devices (`disc0:`, `umd0:`, `ms0:`, `flash0:`), async I/O queue, UMD seek timing |
| **System Dialogs & Utility** | `sceUtility.{h,cpp}`, `Core/Dialog/*` | Save-data dialogs, on-screen keyboard, message dialogs, netconf, adhoc dialogs |
| **Power & Clock** | `scePower.{h,cpp}` | Dynamic CPU/Bus clock scaling (games request 222 MHz or 333 MHz via `scePowerSetClockFrequency`) |

---

## 2. Audio Hardware & Codecs (`Core/HW/SasAudio.*`, `Core/HLE/sceAudio.*`, `sceAtrac.*`)

The PSP audio pipeline has three distinct layers, all cleanly emulated in PPSSPP:
1. **SAS Software Synthesizer (`Core/HW/SasAudio.{h,cpp}`, `SasReverb.{h,cpp}`, `Core/HLE/sceSas.{h,cpp}`):**
   - On real hardware, SAS runs on the Media Engine; to games it looks like a 32-voice hardware sound chip (`PSP_SAS_VOICES_MAX = 32`, `PSP_SAS_MAX_GRAIN = 2048` samples, `PSP_SAS_PITCH_BASE = 0x1000`).
   - Supports PS1/PS2-compatible VAG/ADPCM voices, PCM, noise, ATRAC3 voices, ADSR envelopes (`SasADSRCurveMode`), and multi-mode reverb (`SasReverb`).
2. **Hardware Codec HLE (`sceAtrac.{h,cpp}`, `AtracCtx2.{h,cpp}`, `Atrac3Standalone.{h,cpp}`, `sceAac.*`, `sceAudiocodec.*`, `sceMpeg.{h,cpp}`, `AvcDecoder.*`):**
   - Decodes ATRAC3 / ATRAC3+ audio and H.264/AVC (`PMF` cutscenes) via standalone decoders (`ext/at3_standalone`) and FFmpeg (`MediaEngine.h`).
3. **Audio Output & Mixing (`Core/HLE/sceAudio.{h,cpp}`, `__sceAudio.{h,cpp}`, `Core/HW/GranularMixer.*`, `StereoResampler.*`):**
   - Mixes up to 8 guest PCM hardware channels (44.1 kHz stereo) into the host audio stream with resampling/granular time-stretching to eliminate crackling.

---

## 3. Input, Networking & Ad-Hoc Multiplayer

- **Input (`Core/HLE/sceCtrl.{h,cpp}`, `Core/ControlMapper.{h,cpp}`, `TiltEventProcessor.*`):** Polls D-pad, face/shoulder buttons, analog nub (`0–255`), and optional accelerometer/camera (`Core/HW/Camera.*`).
- **Wireless Ad-Hoc & Infrastructure (`proAdhoc.{h,cpp}`, `AdhocTransport*.cpp`, `SocketManager.*`):** Emulates PSP local Wi-Fi Ad-Hoc multiplayer over LAN, P2P, or relay servers (`proAdhocServer`), plus standard BSD-like `sceNetInet` sockets.

---

## 4. Game Boot Sequence & Media Loaders (`Core/PSPLoaders.{h,cpp}`, `Core/FileLoaders/`, `Core/FileSystems/`)

1. **Media Formats:** Supports `ISO`, compressed `CSO`/`ZSO`, `CHD` (`ext/libchdr`), encrypted/decrypted `PBP` (`EBOOT.PBP`), raw `ELF`/`PRX`, and directory mounts.
2. **Boot Sequence:**
   - Mounts `disc0:` (ISO/UMD filesystem) and `ms0:` (Memory Stick virtual folder).
   - Parses `PARAM.SFO` (`System.cpp`) for title ID, parental/region flags, and `HDRemaster` memory overrides.
   - Loads `disc0:/PSP_GAME/SYSDIR/BOOT.BIN` or `EBOOT.BIN` (ELF/PRX) via `sceKernelLoadModule`, resolves NID imports against `HLETables`, initializes the main user thread (`sceKernelStartThread`), and begins executing MIPS code—**with zero proprietary Sony BIOS files required.**
   - *(Note on `libkirk` / encrypted binaries: Nitro Console must never bundle proprietary keys or circumvent active DRM; it should load legitimately user-dumped, decrypted/homebrew titles or clean user-supplied assets.)*
