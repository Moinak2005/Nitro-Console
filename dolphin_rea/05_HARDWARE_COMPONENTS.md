# 05 — Hardware Devices, Wii IOS HLE & Boot Architecture (Dolphin / GameCube & Wii)

## 1. Core Flipper / Hollywood Hardware Peripherals (`Source/Core/Core/HW/`)

Unlike PS3 and PSP (which abstract almost all hardware behind OS syscalls), GameCube games—and Wii games' graphics/audio/controller paths—program Flipper/Hollywood hardware registers **directly via MMIO**:

| Peripheral | Verified Source Files | Hardware Responsibility |
| :--- | :--- | :--- |
| **Processor Interface (PI)** | `ProcessorInterface.{h,cpp}` | Master IRQ controller (`INTCAUSE`/`INTMASK`), GPU FIFO base/end/write pointers, reset status |
| **Video Interface (VI)** | `VideoInterface.{h,cpp}` | XFB scanout address, NTSC/PAL/480p timing, half-line counters, display interrupts |
| **Memory Interface (MI)** | `MemoryInterface.{h,cpp}` | Protected memory regions, MEM1/MEM2 configuration registers |
| **Audio Interface (AI)** | `AudioInterface.{h,cpp}` | 32 kHz / 48 kHz streaming ADPCM (`StreamADPCM.{h,cpp}`) & DSP DMA audio output to `AudioCommon::Mixer` |
| **DSP & ARAM** | `DSP.{h,cpp}`, `DSPHLE/`, `DSPLLE/` | CPU↔DSP mailboxes, ARAM DMA (`0x00000000`–`0x00FFFFFF`), audio mixing via HLE ucodes or LLE DSP JIT |
| **DVD Interface (DI)** | `DVD/*`, `Source/Core/DiscIO/*` | Optical disc reads, realistic seek/read-speed timing, ISO/GCM/WBFS/RVZ/WIA/CISO/GCZ container streaming |
| **External Interface (EXI)** | `EXI/*`, `GCMemcard/*`, `Sram.{h,cpp}` | SPI-like serial bus hosting Memory Cards (Slots A/B), IPL ROM & RTC/SRAM, Microphone, Broadband Adapter, and Triforce/GBA link |
| **Serial Interface (SI)** | `SI/*`, `GCPad*.{h,cpp}`, `GCKeyboard*.{h,cpp}`, `GBACore.{h,cpp}` | 4× GameCube controller ports (rumble, analog triggers), GC keyboard, and integrated GBA link (`Externals/mGBA`) |
| **Write Gather Pipe** | `GPFifo.{h,cpp}` | 32-byte burst buffer streaming CPU geometry directly into GX FIFO |

---

## 2. Wii Starlet ARM926EJ-S & HLE IOS Kernel (`Source/Core/Core/IOS/`)

On Wii, a secondary **ARM926EJ-S co-processor (Starlet)** runs **IOS** (Nintendo's microkernel OS) and owns the NAND flash filesystem, Bluetooth stack (Wiimotes), USB, SD card, Wi-Fi, and disc encryption/authentication.
- **IPC Bridge (`Core/HW/WII_IPC.{h,cpp}`, `Core/IOS/IOS.{h,cpp}`):**
  - Broadway communicates with Starlet via memory-mapped IPC registers (`WII_IPC`) sending asynchronous command packets (`IPC_CMD_OPEN = 1`, `CLOSE = 2`, `READ = 3`, `WRITE = 4`, `SEEK = 5`, `IOCTL = 6`, `IOCTLV = 7`, `IPC_REPLY = 8`).
  - Dolphin's **`IOS::EmulationKernel`** implements IOS in HLE with realistic reply latency (`IPC_OVERHEAD_TICKS = 2700_tbticks`) scheduled on `CoreTiming`.
- **Emulated IOS Device Nodes (`Source/Core/Core/IOS/`):**
  - `FS/` (`/dev/fs`): Wii NAND virtual filesystem (`WiiSave.{h,cpp}`).
  - `ES/` (`/dev/es`): Title launching, ticket/TMD metadata, content management.
  - `DI/` (`/dev/di`): Wii optical disc access.
  - `USB/` (`/dev/usb/oh0`, `oh1`, Bluetooth HCI): Emulates **Wiimotes** (accelerometer, IR pointer, MotionPlus, Nunchuk, Classic Controller via `Core/HW/Wiimote.{h,cpp}`) and USB peripherals (`hidapi` / `libusb` passthrough).
  - `Network/` (`/dev/net/ip/top`, `kd`, `ncd`, `ssl`), `SDIO/` (`/dev/sdio/slot0`), `STM/` (`/dev/stm/immediate`, `eventhook` for power/reset buttons).

---

## 3. Audio Output Infrastructure (`Source/Core/AudioCommon/`)

- `AudioCommon::Mixer` mixes DSP DMA audio (32/48 kHz), streaming disc ADPCM, and Wiimote speaker audio.
- Pluggable backends: **Cubeb** (`CubebStream`), **WASAPI** (`WASAPIStream`), **OpenAL**, **OpenSLES**, and **Null**, with optional Dolby Pro Logic II decoding (`SurroundDecoder` / `FreeSurround`) and time-stretching.

---

## 4. Boot & Zero-IPL Firmware Architecture (`Source/Core/Core/Boot/`)

- **Zero Proprietary BIOS/IPL Required:**
  - For **GameCube**, Dolphin's HLE BS2 boot loader initializes MEM1, hardware registers, apploader, and `main.dol` directly—booting commercial discs without requiring a GameCube IPL dump (while optionally supporting a legitimate user-supplied IPL ROM for the intro animation and BIOS fonts).
  - For **Wii**, Dolphin creates a clean virtual NAND structure and boots disc/WAD titles directly through `IOS::EmulationKernel` without bundling proprietary Nintendo IOS binaries or keys (supporting legitimate user-supplied NAND backups if the user wants the Wii System Menu).
- **Legal Boundary for Nitro Console:** Follow Dolphin's clean HLE-boot model—never bundling proprietary GameCube IPL ROMs, Wii common keys, or copyrighted NAND files.
