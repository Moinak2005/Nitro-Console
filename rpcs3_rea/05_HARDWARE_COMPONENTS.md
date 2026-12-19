# 05 — Hardware Components, OS HLE & Firmware Boot Architecture (RPCS3 / PlayStation 3)

## 1. Fundamental Architectural Shift: HLE Kernel & OS Emulation vs. Bare-Metal LLE

Unlike PlayStation 1 (DuckStation) and PlayStation 2 (PCSX2), where the emulator boots a raw hardware BIOS ROM and emulates every MMIO peripheral register at the bus level, PlayStation 3 applications run in userland atop **CellOS (Lv2 Kernel)** and a hypervisor (**Lv1**). Games do not talk directly to the Blu-ray controller, HDD SATA bus, Bluetooth radio, or audio DAC; instead, they invoke **Lv2 system calls** (`sc` instruction with syscall ID in `r11`) and dynamically linked **PRX/SPRX firmware modules** (`cellAudio`, `cellPad`, `cellFs`, `cellGcmSys`, `cellSpurs`, `cellSysutil`, `sceNp`).

RPCS3 therefore replaces the Lv1/Lv2 kernel with a **High-Level Emulation (HLE) kernel** (`rpcs3/Emu/Cell/lv2/`) while supporting **both HLE and LLE** for userland `.sprx` system libraries (`rpcs3/Emu/Cell/Modules/`).

---

## 2. Lv2 Kernel & System Call Dispatch

- **Source:** `rpcs3/Emu/Cell/lv2/lv2.cpp`
- **Mechanism:** When a PPU thread executes the PowerPC `sc` (system call) instruction, RPCS3 dispatches via a 1024-entry static table:
  - `g_ppu_syscall_table` (`std::array<std::pair<ppu_intrp_func_t, std::string_view>, 1024>`).
  - Arguments arrive in PowerPC ABI registers `r3`–`r10`; the syscall number is in `r11`; return code (`CELL_OK` or `CELL_*` error) is written to `r3`.
  - Syscall execution frequency is tracked by `ppu_syscall_usage`.
- **Object Handle Management (`rpcs3/Emu/IdManager.h`, `IdManager.cpp`):**
  - All Lv2 kernel objects (PPU threads, SPU thread groups, mutexes, lightweight mutexes, condition variables, event queues, event flags, semaphores, timers, memory containers, PRX modules) are stored in a centralized type-safe registry (`idm`) using the `IdmCompatible` / `IdmSavable` C++20 concepts (`id_base`, `id_step`, `id_count`).
  - Global singleton subsystem state lives in `g_fixed_typemap` (`g_fxo`), a fixed-size type-indexed map (`stx::manual_typemap<void, 0x20'00000, 128>`).

### Key Lv2 Kernel Subsystems (`rpcs3/Emu/Cell/lv2/`)

| Subsystem | Verified Source Files | Hardware/OS Responsibility |
| :--- | :--- | :--- |
| **PPU Threading** | `sys_ppu_thread.{h,cpp}` | Thread creation, join, detach, priority, stack allocation, exit |
| **SPU Management** | `sys_spu.{h,cpp}` | Raw SPU and SPU thread group lifecycle, ELF loading into 256 KB LS, SPU event queues |
| **Synchronization** | `sys_mutex.{h,cpp}`, `sys_lwmutex.{h,cpp}`, `sys_cond.{h,cpp}`, `sys_event.{h,cpp}`, `sys_event_flag.{h,cpp}`, `sys_semaphore.{h,cpp}` | Kernel locks, userland-assisted lightweight mutexes, event queues/ports, sleep queues |
| **Interrupts** | `sys_interrupt.{h,cpp}` | Software interrupt threads and tag/handler bindings (e.g., SPU/RSX interrupt delivery) |
| **Memory & Mapping** | `sys_memory.{h,cpp}`, `sys_mmapper.{h,cpp}` | Main RAM allocation, memory containers, 64 KB / 1 MB page mapping |
| **RSX Bridge** | `sys_rsx.{h,cpp}`, `sys_rsxaudio.{h,cpp}` | RSX context allocation, IOIF/VRAM mapping, flip/VSync callbacks, HDMI/AV audio routing |
| **Timers** | `sys_timer.{h,cpp}` | Periodic and one-shot kernel timers firing into Lv2 event queues |
| **Filesystem & BD** | `sys_fs.{h,cpp}`, `sys_bdemu.{h,cpp}` | POSIX-like file I/O (`cellFs`), Blu-ray disc emulation, HDD/flash paths |
| **Dynamic Modules** | `sys_prx.{h,cpp}` | Loading and relocating `.prx` / `.sprx` shared libraries, NID symbol resolution |
| **HID / Input / BT** | `sys_gamepad.{h,cpp}`, `sys_hid.{h,cpp}`, `sys_bluetooth.{h,cpp}`, `sys_io.{h,cpp}` | USB HID, Bluetooth DualShock 3/Sixaxis, and peripheral I/O |

---

## 3. Audio Hardware & Processing (`cellAudio` + `AudioBackend`)

PS3 has no dedicated hardware DSP like the PS1 SPU or PS2 SPU2; instead, games mix audio on the **Cell SPUs** (using software codecs like `cellAdec` / `cellAtrac` / `MultiStream`) and write 32-bit float PCM blocks into ring-buffered shared memory ports consumed by the OS audio mixer (`cellAudio`).

- **HLE Audio Mixer (`rpcs3/Emu/Cell/Modules/cellAudio.{h,cpp}`, `cellAudioOut.{h,cpp}`):**
  - Operates on fixed **256-sample blocks** (`CELL_AUDIO_BLOCK_SAMPLES = 256`) in 8-, 16-, or 32-block ring buffers (`CELL_AUDIO_BLOCK_8/16/32`) at 48 kHz (`DEFAULT_AUDIO_SAMPLING_RATE = 48000`, up to 8 channels / 7.1 surround).
  - Supports SPU event-flag notifications (`CELL_AUDIO_CREATEEVENTFLAG_SPU`) so SPU audio threads wake precisely when the next 256-sample block (~5.33 ms at 48 kHz) is needed.
- **Host Audio Backend (`rpcs3/Emu/Audio/AudioBackend.{h,cpp}`, `audio_resampler.{h,cpp}`):**
  - Pluggable backends: **Cubeb**, **XAudio2**, **FAudio**, and **Null**.
  - Supports 32 kHz–192 kHz (`AudioFreq`), `FLOAT` / `S16` sample formats (`AudioSampleSize`), stereo / 5.1 / 7.1 (`AudioChannelCnt`), smooth volume ramping (`VolumeParam`), and time-stretching/resampling to prevent crackling when guest emulation speed fluctuates.

---

## 4. Storage, Virtual Filesystem (VFS) & Optical Media

- **Virtual Filesystem (`rpcs3/Emu/VFS.{h,cpp}`):**
  - Maps PS3 virtual device paths (`/dev_hdd0/`, `/dev_bdvd/`, `/dev_flash/`, `/dev_usb000/`, `/app_home/`) to host filesystem directories via `vfs::mount()` / `vfs::unmount()` and translates paths via `vfs::get()` / `vfs::retrieve()`.
  - Handles Windows/POSIX filename portability via surrogate escaping (`vfs::escape`, `vfs::unescape`) and atomic rename/unlink semantics (`vfs::host::unlink` using `MoveFileEx` on Windows to preserve open-file-delete POSIX behavior).
- **Disc & Package Loaders (`rpcs3/Loader/`):**
  - Supports `ELF`, `ISO`, `IRD`, `PSF` (`PARAM.SFO`), `PUP` (firmware updates), `TAR`, `TRP` (trophies), `disc`, `iso_cache`, and `mself`.

---

## 5. Input & Peripheral Ecosystem (`rpcs3/Emu/Io/`)

RPCS3 implements an extensive peripheral layer (93 source files in `rpcs3/Emu/Io/`) feeding `cellPad` and USB/HID syscalls:
- **Standard Input:** `PadHandler` (DualShock 3/4/DualSense, XInput, SDL, MMJoystick, Evdev), `KeyboardHandler`, `MouseHandler`.
- **Specialized Hardware Emulation:** `GunCon3`, `Buzz`, `LogitechG27` (steering wheel), `RB3Midi*` (Rock Band instruments), and NFC toys-to-life portals (`Skylander`, `Dimensions`, `Infinity`).

---

## 6. Networking & PlayStation Network HLE (`rpcs3/Emu/NP/`, `sceNp*`)

- HLE modules (`sceNp`, `sceNp2`, `sceNpTrophy`, `sceNpMatchingInt`, `sceNpCommerce2`, `sceNpClans`, `sceNpTus`) emulate PSN presence, trophies, lobbies, and matchmaking.
- Supports offline stubbing or community replacement servers (RPCN) without bypassing Sony's live PSN servers.

---

## 7. Boot & User-Supplied Firmware Architecture (`rpcs3/Emu/System.{h,cpp}`, `rpcs3/Crypto/`)

- **Zero Bundled Proprietary Firmware:** RPCS3 does **not** ship Sony firmware or encryption keys. Users must legitimately supply the official PlayStation 3 firmware update package (`PS3UPDAT.PUP`).
- **Firmware Installation Flow:** The PUP unpacker (`rpcs3/Loader/PUP.*`, `TAR.*`) extracts official system `.sprx` libraries and fonts into `/dev_flash/`.
- **Hybrid HLE/LLE Module Loading:**
  - During game boot (`System.cpp`, `boot_mode::application`), RPCS3 parses `PARAM.SFO`, loads the game's `EBOOT.BIN` (ELF/SELF), and resolves imported module NIDs (Name Identifiers).
  - For each imported library, RPCS3 either binds an **HLE implementation** (`rpcs3/Emu/Cell/Modules/`) or loads the user-supplied **LLE `.sprx`** from `/dev_flash/sys/external/` into guest PPU memory and recompiles it alongside game code (critical for complex codecs like `libvdec`, `libadec`, `libfiber`, and `libresc`).
- **Clean-Room / Legal Boundary for Nitro Console:** Nitro Console must strictly follow the user-supplied `PS3UPDAT.PUP` model and legally obtained user-dumped titles/keys—never bundling keys, circumventing active DRM, or redistributing Sony `.sprx` binaries.
