# 01 — System Architecture Overview (Lichii / Nintendo Switch)

**Research Subject:** Lichii (`https://github.com/zortos293/Lichii.git`)
**Audited Commit:** `2dada099e81b03c0686a6c0da1da1135a43d3d1b` (`2026-12-19`)
**Target Console:** Nintendo Switch (Tegra X1 / Horizon OS; plus experimental 6-core NX2 extensions in Lichii)
**Primary License:** `GPL-3.0-or-later` (`LICENSE.txt`, per-file SPDX tags)

---

## 1. Nintendo Switch Hardware Architecture

The Nintendo Switch (2017) is a modern **64-bit ARMv8-A mobile SoC** (**NVIDIA Tegra X1**) pairing a quad-core Cortex-A57 CPU (extended to 6 virtual cores in Lichii for NX2 testing) with a desktop-grade **NVIDIA Maxwell GPU**, 4 GB LPDDR4 Unified Memory, and Nintendo's capability-based **Horizon OS** microkernel:

| Hardware Subsystem | Original Switch Specification | Lichii Emulation Strategy |
| :--- | :--- | :--- |
| **Main CPU** | Quad-core **ARM Cortex-A57** (ARMv8-A AArch64/AArch32, 1020 MHz, NEON SIMD; `NUM_CPU_CORES = 6` in Lichii) | **Dynarmic** (`src/dynarmic/`) ARMv8 → x86-64/ARM64 JIT (with x64 AOT pre-compilation) + **NCE** (`core/arm/nce/`) native execution on ARM64 hosts |
| **GPU** | **NVIDIA Tegra X1 Maxwell** (256 CUDA cores, `Maxwell3D`, `KeplerCompute`, `MaxwellDMA`, `Fermi2D`, MME Macro Engine, `Host1x` NVDEC) | `src/video_core/` (`dma_pusher`, `engines/*`, `macro_turing_jit`, `gpu_split`) + dedicated SSA **`src/shader_recompiler/`** → **Vulkan** / OpenGL |
| **Memory** | **4 GB LPDDR4 UMA** (`DramMemoryMap::Base = 0x80000000`), 39-bit guest virtual address space (512 GB) + separate 40-bit GPU virtual address space | `DeviceMemory` (`Common::HostMemory`) + `DeviceMemoryManager` + `GpuDirtyMemoryManager` + `video_core/memory_manager` (GPU GMMU) |
| **Audio** | Tegra **ADSP** (`AudioRenderer` command-list DSP) + hardware **Opus** decoding | `src/audio_core/` (`adsp/`, `audio_render_manager`, `opus/`, `sink/` Cubeb/SDL2/Oboe) |
| **OS & Kernel** | **Horizon OS** microkernel (SVCs, capability handles, CMIF IPC services: `nvdrv`, `am`, `hid`, `vi`, `fs`, `audren`) | **100% HLE Horizon OS Kernel & Services** (`src/core/hle/kernel/`, `src/core/hle/service/`) + user-supplied system keys/firmware fonts |
| **Timing** | `BASE_CLOCK_RATE = 1.02 GHz`, ARMv8 generic counter `CNTFREQ = 19.2 MHz`, multicore host threads | `Core::Timing::CoreTiming` (host wall-clock synchronized) + `GlobalSchedulerContext` |

---

## 2. Why Lichii Completes Nitro Console's Universal Emulation Framework

As the **8th and final emulator** in this REA series, Lichii completes Nitro Console's coverage of every major console architecture generation (MIPS32 → MIPS64/VU → PowerPC32/64 → x86-32 → **ARMv8-A AArch64**) and introduces **four modern architectural breakthroughs**:

1. **ARMv8-A AArch64/AArch32 JIT + Exclusive Monitor + AOT Module Pre-Compilation (`src/dynarmic/`, `core/arm/`):** Introduces 64-bit ARMv8 + NEON SIMD emulation, `LDXR`/`STXR` exclusive monitors across 6 concurrent cores, and pre-compiling mapped AArch64 modules on x64 before guest startup (commit `2dada099`).
2. **Standalone SSA Shader Recompiler with Vendor Workaround Passes (`src/shader_recompiler/`):** Decouples guest GPU microcode (Maxwell SASS) into a dedicated library with 20+ SSA IR passes (`ssa_rewrite_pass`, `global_memory_to_storage_buffer_pass`, `lower_fp16_to_fp32`, `lower_int64_to_int32`, `vendor_workaround_pass`) targeting **direct SPIR-V** and GLSL.
3. **Dual Virtual Address Spaces (39-Bit CPU MMU + 40-Bit GPU GMMU):** Unlike PS3/Xbox 360 where the GPU accesses physical RAM directly, Switch's Maxwell GPU has its **own 40-bit virtual page table (`video_core/memory_manager.h`)** mapping sparse GPU addresses onto physical DRAM.
4. **Capability-Based HLE Microkernel & CMIF IPC (`core/hle/kernel/`, `core/hle/service/`):** Cleanly separates low-level kernel SVCs (`KProcess`, `KThread`, `KHandleTable`, `KAddressArbiter`) from modular IPC service servers (`nvdrv`, `hid`, `vi`, `audren`, `fs`).
