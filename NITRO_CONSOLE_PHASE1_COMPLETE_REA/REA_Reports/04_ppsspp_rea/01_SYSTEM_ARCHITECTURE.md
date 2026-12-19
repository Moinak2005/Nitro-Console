# 01 — System Architecture Overview (PPSSPP / PlayStation Portable)

**Research Subject:** PPSSPP (`https://github.com/hrydgard/ppsspp.git`)
**Audited Commit:** `50d1ddced94712bf6d2819c9be2a027bdb86a6c2` (`2026-12-19`)
**Target Console:** Sony PlayStation Portable (PSP-1000 / PSP-2000+ Slim)
**Primary License:** `GPL-2.0-or-later` (with MIT-licensed `Common/GPU/thin3d.*` and BSD-compatible PSPSDK headers)

---

## 1. PlayStation Portable Hardware Architecture

The PlayStation Portable (2004) sits architecturally between the PlayStation 2 and PlayStation 3: it is a **single-core MIPS32R2 handheld** with a powerful vector coprocessor (**VFPU**), a fixed-function 3D **Graphics Engine (GE)**, a second MIPS32R2 **Media Engine (ME)** dedicated to audio/video decoding, and a lightweight real-time operating system (**PSP Kernel / `sceKernel`**) through which all commercial games run.

| Hardware Subsystem | Original PSP Specification | PPSSPP Emulation Strategy |
| :--- | :--- | :--- |
| **Main CPU** | MIPS32R2 **Allegrex** (1–333 MHz, default 222 MHz), little-endian, FPU + **VFPU** (128× 32-bit float matrix unit) | **IR-Based Multi-Target JIT** (`Core/MIPS/IR/` → `X64IRJit` / `ARM64` / `RiscV` / `IRInterpreter`) + `blockShadow` O(1) dispatch |
| **Media Engine (ME)** | Second MIPS32R2 Allegrex + 2 MB eDRAM + hardware AVC/ATRAC3+ decoders | **HLE Codecs** (`Core/HW/MediaEngine`, `SasAudio`, `Atrac3Standalone`) for commercial games; optional LLE `MeCore` for POPS/homebrew |
| **Graphics Engine (GE)** | 166 MHz fixed-function 3D pipeline (256 command registers, hardware skinning, splines/beziers, 2 MB eDRAM VRAM) | Display-list interpreter (`GPUCommon`) + **JIT Vertex Decoder** + **Dynamic Shader Generator** (`VertexShaderGenerator` / `FragmentShaderGenerator`) → `thin3d` (Vulkan / D3D11 / GL / Metal) |
| **Memory** | 32 MB main RAM (64 MB on PSP-2000+), 2 MB VRAM, 16 KB Scratchpad | Single masked 1 GB virtual arena (`Memory::base`, `MEMVIEW32_MASK = 0x3FFFFFFF`) with physical segment mirroring |
| **OS & Firmware** | Sony PSP Kernel (`sceKernel*`), NID-linked modules, UMD/Memory Stick FS | **100% HLE Kernel (`Core/HLE/`)** — boots commercial games with **zero proprietary BIOS or firmware files** |
| **Timing** | Variable CPU clock (222/333 MHz), 60 Hz display VBlank, cooperative/preemptive kernel threads | Deterministic cycle-based **`CoreTiming`** event scheduler (`Core/CoreTiming.{h,cpp}`) |

---

## 2. Why PPSSPP's Architecture Matters for Nitro Console

PPSSPP bridges the two major emulation paradigms observed across DuckStation/PCSX2 and RPCS3:
1. **Zero-BIOS HLE Kernel + Deterministic Cycle Scheduler:** Unlike RPCS3 (which runs host-multithreaded on wall-clock time and requires user-supplied `.sprx` firmware), PPSSPP proves that an OS-backed console with a single main CPU can combine **100% HLE syscalls** with a **deterministic cycle-counted `CoreTiming` loop**, enabling instant save-states, rewind (`SaveStateRewind`), and rock-solid reproducibility.
2. **Portable IR-Based JIT (`Core/MIPS/IR/`):** Rather than writing separate ad-hoc MIPS→x64, MIPS→ARM64, and MIPS→RISC-V frontends, PPSSPP lifts MIPS+VFPU instructions (eliminating branch delay slots and VFPU prefix state) into a clean linear **`IROp`** stream, runs target-independent optimization passes (`IRPassSimplify`), and lowers to native backends.
3. **JIT-Compiled Vertex Decoding (`VertexDecoderX86`):** PSP games submit arbitrary packed vertex layouts (8/16-bit positions, weights, colors, UVs) every frame; PPSSPP compiles tiny native x64/ARM64 micro-kernels on the fly to unpack vertex buffers at gigabytes per second.
4. **Lightweight Graphics RHI (`thin3d`):** A clean, MIT-licensed thin wrapper (`Common/GPU/thin3d.h`) separating console GPU logic from Vulkan/D3D11/Metal/GLES specifics.

---

## 3. Session Lifecycle (`Core/System.{h,cpp}`, `Core/Core.{h,cpp}`)

1. `PSP_InitStart()` (`Core/System.cpp`) identifies the media type (`Core/PSPLoaders.cpp`: ISO, CSO, CHD, PBP, ELF, PRX) and configures model RAM size (`RAM_NORMAL_SIZE = 32 MB` or `RAM_DOUBLE_SIZE = 64 MB`).
2. `Memory::Init()` maps the masked fastmem arena and allocates `blockShadow`.
3. `CoreTiming::Init()`, `HLEInit()`, `GPU_Init()`, and `MIPSState::Init()` initialize the kernel module tables, display-list processor, and CPU/JIT backend.
4. `EmuThread` runs the main execution slice loop: execute JIT blocks until `downcount <= 0` → `CoreTiming::Advance()` → dispatch HLE timers/VBlank/audio/GE interrupts → repeat.
5. `PSP_Shutdown()` tears down JIT caches, GPU resources, HLE kernel objects, and unmaps `Memory::base`.
