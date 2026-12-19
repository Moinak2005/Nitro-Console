# 01 — System Architecture Overview (Xenia / Xbox 360)

**Research Subject:** Xenia (`https://github.com/xenia-project/xenia.git`)
**Audited Commit:** `95a5c3ee250f80c3b9d139658649d9ffb6db3eec` (`2026-02-18`)
**Target Console:** Microsoft Xbox 360 (2005)
**Primary License:** `BSD-3-Clause` (Permissive, Copyright Ben Vanik)

---

## 1. Xbox 360 Hardware Architecture

The Xbox 360 is a **symmetric multicore PowerPC64 console** with a unified-shader ATI GPU (**Xenos**) featuring a 10 MB on-die **EDRAM** daughter die, 512 MB of unified GDDR3 RAM, a hardware **XMA** audio decoder, and a Windows-NT-derived microkernel (`xboxkrnl` + `xam`):

| Hardware Subsystem | Original Xbox 360 Specification | Xenia Emulation Strategy |
| :--- | :--- | :--- |
| **Main CPU** | **IBM Xenon** — 3× 64-bit Big-Endian PowerPC cores @ 3.2 GHz (6 hardware SMT threads), **VMX128** (128× 128-bit vector regs) | Custom **HIR Compiler** (`src/xenia/cpu/hir/`, `compiler/passes/`, `ppc/`) → **x86-64 Backend** (`backend/x64/`) on native host OS threads |
| **GPU** | **ATI Xenos** (500 MHz, 48 unified shader ALUs, PM4 Type 0–3 command packets, **10 MB EDRAM** with hardware MSAA & resolve, memexport) | PM4 `CommandProcessor` → **Direct Binary Shader Translators** (`dxbc_shader_translator*` for D3D12, `spirv_shader_translator*` for Vulkan) + EDRAM ROV/RT cache |
| **Memory** | **512 MB Unified GDDR3 RAM** mapped across multiple virtual/physical page-size windows (`0x00000000`..`0xE0000000`) | Multi-heap 4 GB `virtual_membase_` + 512 MB `physical_membase_` (`src/xenia/memory.h`) with OS virtual-memory aliasing |
| **Audio (APU)** | **XMA** hardware audio decoder (up to 256 contexts) + 48 kHz PCM output | HLE/LLE `XmaDecoder` (`src/xenia/apu/xma_decoder.*`) + **XAudio2** / **SDL** drivers |
| **OS & Boot** | `xboxkrnl.exe` + `xam.xex` (Windows NT-derived kernel & system services) + `.xex` executables | **100% HLE Kernel (`src/xenia/kernel/`)** — boots commercial `.xex` / ISO / STFS titles with **zero proprietary Xbox 360 BIOS or NAND files** |
| **Timing** | 50 MHz PowerPC TimeBase (`mftb`), 60 Hz VBlank, 6 concurrent SMT threads | Host wall-clock monotonic `Clock` (`src/xenia/base/clock.h`, raw `RDTSC` / QPC) + native host threads |

---

## 2. Why Xenia Is a Cornerstone Reference for Nitro Console

Xenia brings **four standout architectural breakthroughs** that complement DuckStation, PCSX2, RPCS3, PPSSPP, Dolphin, and xemu:

1. **Direct Binary Shader Translation (Zero Intermediate GLSL/HLSL String Parsing):** Instead of emitting text GLSL strings and invoking `glslang` at runtime (like RPCS3, PPSSPP, Dolphin, and xemu), Xenia translates ATI Xenos VLIW microcode **directly into binary DXBC (`dxbc_shader_translator*`) for D3D12 and binary SPIR-V (`spirv_shader_translator*`) for Vulkan**—cutting shader compilation latency dramatically!
2. **Purpose-Built SSA-Style HIR Compiler (`src/xenia/cpu/hir/` + `compiler/passes/`):** Unlike LLVM (huge binary footprint, slow compile times) or ad-hoc direct emitters (hard to optimize), Xenia's custom **High-Level IR (HIR)** runs 13 modular optimization passes (`ContextPromotionPass`, `ConstantPropagationPass`, `MemorySequenceCombinationPass`, `RegisterAllocationPass`) in microseconds—hitting the sweet spot between JIT compile latency and generated x64 code quality.
3. **10 MB EDRAM Emulation via D3D12 ROV / Vulkan Fragment-Shader-Interlock (`render_target_cache.h`):** Solves ATI Xenos's unique 10 MB tiled EDRAM (where games alias color and depth targets at arbitrary EDRAM tile offsets and resolve to 512 MB shared RAM) using modern GPU **Rasterizer Ordered Views (ROV)** and byte-address buffers.
4. **Zero-BIOS HLE NT-Style Kernel (`src/xenia/kernel/`):** Boots commercial Xbox 360 `.xex` games directly without needing an Xbox 360 NAND dump or console keys, cleanly modeling NT kernel objects (`XThread`, `XEvent`, `XMutant`, `XSemaphore`, `XTimer`, `XFile`, `XSymbolicLink`).
