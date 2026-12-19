# 01 — System Architecture Overview (PCSX2 / PlayStation 2)

**Research Subject:** PCSX2 (`https://github.com/PCSX2/pcsx2.git`)  
**Analyzed Commit:** `65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b`  
**Target Console:** Sony PlayStation 2 (PS2)  
**Target Framework:** Nitro Console Universal Emulation System

---

## 1. Executive Architectural Summary

Unlike the single-CPU PlayStation 1, the PlayStation 2 is a **heterogeneous multi-processor streaming architecture** centered on two asymmetric CPUs, two programmable 128-bit SIMD Vector Units, a 10-channel EE DMA controller, an MPEG-2 Image Processing Unit (IPU), a 4 MB embedded-DRAM Graphics Synthesizer (GS), and a full PlayStation 1 R3000A CPU repurposed as the I/O Processor (IOP) driving SPU2, CDVD, SIO2, USB, FireWire, and DEV9.

PCSX2 reproduces this multi-chip topology using a **three-thread decoupled execution pipeline**:
1. **EE / IOP Core Thread:** Executes the 294.912 MHz Emotion Engine (R5900), 36.864 MHz IOP (R3000A), VU0 (Macro/Micro), VIF0/VIF1, GIF arbitration, DMAC, IPU, SPU2, CDVD, and SIF inter-processor FIFOs on a unified cycle timeline.
2. **MTGS Thread (`MTGS`, `pcsx2/MTGS.{h,cpp}`):** Dedicated Graphics Synthesizer rendering thread consuming GS packets over an **8 MB lock-free ring buffer** (`RingBufferSizeFactor = 19` → `524,288 × 128-bit` entries) to parallelize host D3D12/Vulkan/OpenGL/Metal/Software rasterization from EE execution.
3. **MTVU Thread (`VU_Thread`, `pcsx2/MTVU.{h,cpp}`):** Optional dedicated VU1 thread consuming VU1 microprograms and VIF1 unpacks over a **16 MB SPSC ring buffer** (`(_1mb * 16) / sizeof(s32)`), exploiting the fact that most PS2 games treat VU1 as a unidirectional geometry pipeline feeding GIF Path 1.

---

## 2. Original PlayStation 2 Hardware Model

| Hardware Subsystem | Original PS2 Specification | PCSX2 Implementation (`pcsx2/`) |
| :--- | :--- | :--- |
| **Emotion Engine (EE)** | 294.912 MHz MIPS-III/IV R5900 (128-bit MMI SIMD, 64-bit GPRs, 48-entry TLB, 16 KB Scratchpad, COP1 FPU) | `R5900.{h,cpp}`, `MMI.cpp`, `FPU.cpp`, `COP0.{h,cpp}`, `x86/iR5900*`, `arm64/` |
| **Vector Units (VU0 / VU1)** | Dual 128-bit VLIW FP vector processors (VU0: 4 KB micro/4 KB data, COP2 macro + micro; VU1: 16 KB micro/16 KB data + XGKICK→GIF) | `VU.h`, `VU0*.cpp`, `VU1*.cpp`, `x86/microVU*`, `MTVU.{h,cpp}` |
| **VIF0 / VIF1** | Vector Unit Interfaces unpacking compressed vertex streams & driving VU micro-execution | `Vif.{h,cpp}`, `Vif_Unpack*.{h,cpp}`, `x86/Vif_Dynarec.cpp`, `Vif1_MFIFO.cpp` |
| **GIF** | Graphics Interface arbitrating Path 1 (VU1 XGKICK), Path 2 (VIF1 DIRECT), Path 3 (EE DMA2) | `Gif.{h,cpp}`, `Gif_Unit.{h,cpp}` |
| **Graphics Synthesizer (GS)** | 147.456 MHz rasterizer with **4 MB swizzled eDRAM** (page/block/column layout), fixed-function pipeline | `GS/GSState.{h,cpp}`, `GS/GSLocalMemory.{h,cpp}`, `GS/Renderers/{HW,SW,DX12,Vulkan,DX11,OpenGL,Metal}/` |
| **EE Main RAM & ROMs** | 32 MB RDRAM (expandable to 128 MB devkit), 16 KB Scratchpad, 4 MB Boot ROM + 4 MB ROM1 + 4 MB ROM2 | `MemoryTypes.h`, `Memory.{h,cpp}`, `vtlb.{h,cpp}` |
| **EE DMAC** | 10-channel 128-bit DMA controller (`VIF0`, `VIF1`, `GIF`, `IPU0`, `IPU1`, `SIF0`, `SIF1`, `SIF2`, `SPR0`, `SPR1`) with Chain/MFIFO/Stall modes | `Dmac.{h,cpp}` |
| **IPU** | Hardware MPEG-1/2 macroblock decoder (VLC, IDCT, CSC YUV→RGB) | `IPU/IPU*.{h,cpp}`, `IPU/mpeg2_vlc.h` |
| **IOP (I/O Processor)** | 36.864 MHz MIPS R3000A (PS1 CPU) with 2 MB IOP RAM (expandable to 8 MB), 13-channel IOP DMA, 6 timers | `R3000A.{h,cpp}`, `IopMem.{h,cpp}`, `IopDma.{h,cpp}`, `IopCounters.{h,cpp}`, `x86/iR3000A*` |
| **SIF / SBUS** | Sub-system Interface bridging EE ↔ IOP via 3 bidirectional 128-word FIFOs (`SIF0`, `SIF1`, `SIF2`) | `Sif.{h,cpp}`, `Sif0.cpp`, `Sif1.cpp`, `sif2.cpp` |
| **SPU2** | Dual 24-voice (48 total) ADPCM cores @ 48 kHz (44.1 kHz in PSX mode), 2 MB SPU2 RAM, dual reverb | `SPU2/*.{h,cpp}` |
| **CDVD** | CD/DVD optical drive + Mechacon (NVRAM, RTC, region/disc auth) | `CDVD/*.{h,cpp}` |
| **Peripherals** | SIO2 (DualShock 2 / 8 MB Memory Cards / Multitap), OHCI USB, IEEE 1394 FireWire, DEV9 (HDD ATA + SMAP Ethernet) | `SIO/`, `USB/`, `FW.{h,cpp}`, `DEV9/` |

---

## 3. VM Orchestration & Boot Lifecycle (`pcsx2/VMManager.{h,cpp}`, `pcsx2/ps2/BiosTools.{h,cpp}`)

PCSX2 manages the console session via `namespace VMManager` (`VMState`: Shutdown, Initializing, Running, Paused, Stopping):
1. **BIOS Loading (`BiosTools`):** Requires a legitimate user-supplied 4 MB PS2 BIOS dump (`ROM`, optionally `ROM1`/`ROM2` + `NVM` NVRAM file). Identifies BIOS region/version and supports both **Full Boot** (BIOS intro → OSD → disc) and **Fast Boot** (intercepting OSD/ConfigParam syscalls to boot directly into the disc's `SYSTEM.CNF` ELF executable).
2. **Memory & Subsystem Allocation:** Allocates `EEVM_MemoryAllocMess` (128 MB RAM reservation, 16 KB Scratchpad, ROMs), `IopVM_MemoryAllocMess`, initializes `vtlb_Init()`, resets EE/IOP/VU0/VU1/DMAC/VIF/GIF/IPU/SPU2/CDVD/SIO2, and launches `MTGS::StartThread()` (and `vu1Thread.Open()` if MTVU is enabled).
3. **Per-Game Compatibility (`GameDatabase.{h,cpp}`):** Loads `GameIndex.yaml` keyed by disc serial to automatically apply cycle-rate, VU clamping, GS hardware-renderer upscaling/CRC workarounds, and MTVU safety flags.

---

## 4. Key Architectural Takeaways for Nitro Console

1. **Multi-Processor Extension of the Universal Framework:** Unlike PS1's single CPU, PS2 requires Nitro's Universal Framework to support **co-scheduled heterogeneous cores** (EE @ 294.912 MHz + IOP @ 36.864 MHz at an exact 8:1 clock ratio) plus **asynchronous co-processor/GPU worker threads** (`MTGS` and `MTVU` ring buffers).
2. **Shared DNA with PS1:** The PS2's IOP *is* an R3000A CPU running at 36.864 MHz (with 2 MB RAM and PS1-derived DMA/Timers/SIO/SPU architecture), meaning clean-room MIPS R3000A knowledge from `Nitro.PS1` directly informs `Nitro.PS2`'s IOP—while respecting PS2-specific IOP extensions (13 DMA channels, SPU2, SIO2, CDVD, SIF).
