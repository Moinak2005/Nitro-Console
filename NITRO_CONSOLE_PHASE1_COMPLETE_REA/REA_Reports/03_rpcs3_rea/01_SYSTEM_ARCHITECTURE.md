# 01 — System Architecture Overview (RPCS3 / PlayStation 3)

**Research Subject:** RPCS3 (`https://github.com/RPCS3/rpcs3.git`)  
**Analyzed Commit:** `ffbb3493f8d33e1fbabec40182d5292a3cdc69ef`  
**Target Console:** Sony PlayStation 3 (PS3)  
**Target Framework:** Nitro Console Universal Emulation System

---

## 1. Executive Architectural Summary

The PlayStation 3 represents a paradigm shift from PS1 and PS2 emulation: it is a **64-bit big-endian, multi-core, OS-hosted modern console** powered by IBM/Sony/Toshiba's **Cell Broadband Engine** (1 dual-threaded PowerPC64 PPU + 6 game-accessible 128-bit SIMD SPUs) paired with an **NVIDIA NV47-derived programmable-shader GPU (RSX)**, 256 MB XDR Main RAM, and 256 MB GDDR3 VRAM.

Because PS3 games do not hit bare metal directly—they run on top of Sony's **Lv2 GameOS kernel** and dynamically linked `.sprx` firmware libraries—RPCS3 adopts a **Hybrid HLE-Kernel + LLE-CPU/RSX architecture**:
- **HLE Lv2 Kernel (`rpcs3/Emu/Cell/lv2/`):** Directly implements PS3 OS syscalls (threads, mutexes, semaphores, event queues, memory management, VFS, SPU thread groups, RSX context/command ring setup) on host OS primitives.
- **Hybrid HLE/LLE Modules (`rpcs3/Emu/Cell/Modules/`):** Provides HLE implementations of core firmware libraries (`cellGcmSys`, `cellAudio`, `cellPad`, `cellFs`, etc.) while executing user-supplied official PS3 firmware `.sprx` libraries directly on the emulated PPU/SPUs when needed for accuracy.
- **Native Host Multicore Threading:** Every guest `ppu_thread`, `spu_thread`, and `rsx::thread` executes concurrently on its own **real host OS thread**, synchronized via host wall-clock timebase (`get_timebased_time`), 128-byte atomic memory reservations (`vm::g_reservations`), and Lv2 kernel synchronization objects—abandoning the single-threaded cycle-counter loop used in PS1/PS2.

---

## 2. Original PlayStation 3 Hardware Model

| Hardware Subsystem | Original PS3 Specification | RPCS3 Implementation (`rpcs3/Emu/`) |
| :--- | :--- | :--- |
| **Cell PPU** | 3.2 GHz 64-bit Big-Endian PowerPC (PPE, 2 hardware threads, 32 GPRs, 32 FPRs, 32 × 128-bit VMX/AltiVec VRs) | `Cell/PPUThread.{h,cpp}`, `PPUInterpreter.{h,cpp}`, `PPUTranslator.{h,cpp}` (LLVM) |
| **Cell SPUs (6 usable)** | 3.2 GHz 128-bit SIMD RISC (128 × 128-bit registers, **256 KB Local Store** each, **MFC** DMA & atomic engine) | `Cell/SPUThread.{h,cpp}`, `RawSPUThread.{h,cpp}`, `MFC.{h,cpp}`, `SPULLVMRecompiler.cpp`, `SPUASMJITRecompiler.{h,cpp}` |
| **Main & Video RAM** | 256 MB XDR Main RAM + 256 MB GDDR3 RSX VRAM (mapped into 32-bit effective address space) | `Memory/vm.{h,cpp}`, `vm_reservation.h`, `vm_ptr.h` |
| **RSX "Reality Synthesizer"** | 500 MHz NVIDIA NV47/G70-class programmable GPU (Vertex & Fragment microcode, FIFO command buffer, ZCULL) | `RSX/RSXThread.{h,cpp}`, `RSXFIFO.{h,cpp}`, `RSX/Program/*`, `RSX/VK/*`, `RSX/GL/*` |
| **Audio** | Software-mixed via SPU/PPU through `cellAudio` (48 kHz multi-channel PCM) | `Cell/Modules/cellAudio.{h,cpp}`, `Audio/{Cubeb,XAudio2,FAudio}/` |
| **Storage / Optical / VFS** | Blu-ray drive + internal HDD + Virtual File System (`/dev_hdd0`, `/dev_bdvd`, `/dev_flash`) | `VFS.{h,cpp}`, `Loader/{ELF,ISO,PUP,PSF,disc}.*`, `Cell/lv2/sys_fs.{h,cpp}` |
| **Peripherals & Network** | DualShock 3 / Sixaxis, USB HID/Instruments/Portals, Bluetooth, Ethernet/PSN (`NP`) | `Io/*` (93 files), `NP/*`, `Cell/Modules/cellPad*` |

---

## 3. System Lifecycle & Boot Sequence (`rpcs3/Emu/System.{h,cpp}`, `rpcs3/Loader/`)

1. **Firmware Installation (Legitimate User-Supplied `PUP`):** Users install an official PS3 System Software update (`PS3UPDAT.PUP`), unpacked via `Loader/PUP.{h,cpp}` into `/dev_flash` to supply legitimate `.sprx` libraries and system fonts. No proprietary firmware or keys are redistributed.
2. **Executable & Disc Loading (`System.cpp`, `Loader/`):** Mounts game directory/ISO into `VFS` (`/dev_bdvd`, `/dev_hdd0`), parses `PARAM.SFO` (`Loader/PSF`), loads the guest ELF/SELF executable (with user-supplied decryption keys/IRD validation when applicable), and maps PPU ELF segments into the 4 GB virtual address space (`vm`).
3. **AOT / Pre-Execution LLVM Compilation:** `PPUAnalyser` discovers PPU functions across the main executable and loaded `.sprx` modules, compiling them via **LLVM** (`PPUTranslator`) into a persistent host object cache on disk before spawning the main `ppu_thread` and `rsx::thread`.

---

## 4. Key Architectural Takeaways for Nitro Console

1. **HLE-Kernel Console Class:** PS3 (and later PSP, Xbox 360, Switch) proves Nitro Console's Universal Framework must support **two distinct emulation paradigms**:
   - **Bare-Metal LLE Cycle-Driven** (PS1, PS2, GC/Wii, Original Xbox).
   - **OS-Hosted HLE-Kernel + Host-Multicore** (PS3, PSP, Xbox 360, Switch), requiring shared `VfsManager`, `HandleTable` (`IdManager`), `BigEndian` memory helpers, and `AtomicReservation` primitives.
2. **LLVM AOT/JIT Tier:** For complex 64-bit/128-bit RISC ISAs (Cell PPU, Cell SPU, Xbox 360 Xenon, Switch ARM64), an LLVM-based compiler backend (with disk-cached native binaries) delivers far higher code quality than hand-written per-block assemblers alone.
