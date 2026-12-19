# 05 — Hardware Devices, HLE Kernel & Boot Architecture (Xenia / Xbox 360)

## 1. Zero-BIOS HLE NT-Derived Kernel (`src/xenia/kernel/`)

Like PPSSPP and Dolphin—and unlike xemu (which boots retail BIOS ROMs)—**Xenia boots commercial Xbox 360 games with zero proprietary firmware or NAND dumps.** Every `xboxkrnl.exe` and `xam.xex` ordinal export is implemented in clean C++ HLE inside `src/xenia/kernel/`.

### Kernel Architecture & Object Model (`src/xenia/kernel/`)
- **Ordinal Export Resolution (`src/xenia/cpu/export_resolver.{h,cc}`):**
  - Xbox 360 `.xex` executables import kernel/system functions by **integer ordinal** (grouped by module: `xboxkrnl.exe`, `xam.xex`, `xbdm.xex`).
  - `ExportResolver` binds each ordinal directly to a native C++ trampoline callable straight from compiled PowerPC JIT code.
- **NT-Style Kernel Object Table (`kernel_state.{h,cc}`, `xobject.{h,cc}`):**
  - Models Windows NT kernel primitives natively: `XThread` (mapped 1:1 to host OS threads with `PPCContext`), `XEvent`, `XMutant` (mutex), `XSemaphore`, `XTimer`, `XFile`, `XIOCompletion`, `XNotifyListener`, `XSocket`, `XSymbolicLink`, `XEnumerator`, and `XModule` (`user_module.*`, `kernel_module.*`).
- **System Modules (`kernel/xboxkrnl/`, `kernel/xam/`, `kernel/xbdm/`):**
  - `xboxkrnl`: Threading, virtual/physical memory allocation (`MmAllocatePhysicalMemoryEx`), filesystem I/O, video display (`VdSwap`, `VdInitializeRingBuffer`), audio (`XAudioRegisterRenderDriverClient`), and crypto/compression (`lzx.cc`).
  - `xam`: User profiles, achievements, save-game containers, controller input (`XamInputGetState`), system UI notifications, and content enumeration.

---

## 2. XMA Audio Hardware & Output (`src/xenia/apu/`)

Xbox 360 features a dedicated hardware **XMA / XMA2** (WMA Pro-derived) audio decompression unit capable of decoding up to 256 concurrent compressed audio streams directly from 512 MB RAM:
- **XMA Register File & Decoder (`xma_register_file.*`, `xma_decoder.*`, `xma_context.*`):**
  - Games write XMA stream contexts (input buffer pointers, bit offsets, loop points, output ring buffers) into physical RAM and ring the XMA MMIO doorbell (`0x7FEA0000`).
  - `XmaDecoder` runs a dedicated background thread decoding XMA packets (via FFmpeg's `avcodec` XMA1/XMA2 decoder) into 48 kHz 16-bit PCM ring buffers and raising completion callbacks.
- **Audio Output (`audio_system.*`, `audio_driver.*`, `xaudio2/`, `sdl/`):**
  - Streams mixed 5.1 / stereo 48 kHz PCM frames (256-sample / 5.33 ms intervals) directly to **XAudio2** (Windows primary) or **SDL**.

---

## 3. Virtual Filesystem, Storage & Input (`src/xenia/vfs/`, `src/xenia/hid/`)

- **Virtual Filesystem (`src/xenia/vfs/`):**
  - Mounts `game:\` (`.xex` directory, `.iso` / XGD2/XGD3 disc image, `STFS` LIVE/PIRS/CON packages), `cache:\`, `hdd:\`, and `content:\` transparently to host storage via `XSymbolicLink`.
- **Input (`src/xenia/hid/`):**
  - Maps Xbox 360 XInput controllers directly to Windows **XInput** / **WinKey** / **SDL** with near-zero translation overhead (since Xbox 360 introduced the XInput standard!).

---

## 4. Game Boot Sequence (`src/xenia/emulator.{h,cc}`, `cpu/xex_module.{h,cc}`)

1. `Emulator::LaunchPath()` detects the title container (`.xex`, `.iso`, `STFS` package) and mounts `game:\` via `vfs`.
2. `XexModule` (`src/xenia/cpu/xex_module.cc`) parses the XEX2 header, decompresses the executable image (`lzx.cc`), maps code/data sections into `Memory` (`0x82000000` typical base), and resolves `xboxkrnl`/`xam` ordinal imports via `ExportResolver`.
3. `KernelState` spawns the main `XThread` at the `.xex` entry point, which initializes Direct3D 9 (Xbox 360 variant—writing PM4 packets to `CommandProcessor`), registers XAudio2 callbacks, and begins executing across up to 6 concurrent host threads—**with zero proprietary Xbox 360 BIOS, hypervisor, or NAND files required.**
4. **Legal Compliance Note:** Xenia only loads legitimately user-dumped, decrypted/standard `.xex` and disc/STFS content without bundling proprietary Microsoft system firmware or bypassing active online DRM.
