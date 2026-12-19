# 08 — Universal Components Extraction (Category 1 & Shared Category 3)

This document classifies every architectural principle from Xenia that strengthens **Nitro Console's shared Universal Emulation Framework**—building cumulatively across **PS1 → PS2 → PS3 → PSP → GameCube/Wii → Original Xbox → Xbox 360**.

---

## 1. Category 1 — Universal Infrastructure Additions

### A. Modular SSA-Style HIR Compiler (`Nitro.Jit.HIR`)
- **Originated in:** `src/xenia/cpu/hir/` + `src/xenia/cpu/compiler/passes/` (`ContextPromotionPass`, `ConstantPropagationPass`, `MemorySequenceCombinationPass`, `DeadCodeEliminationPass`, `RegisterAllocationPass`).
- **Why Universal:** Gives Nitro Console a fast-compiling, zero-bloat optimizing compiler tier right between PPSSPP's lightweight linear IR (`Nitro.Jit.IR`) and RPCS3's heavyweight LLVM AOT (`Nitro.Jit.Llvm`)—ideal for 64-bit multicore consoles (Xbox 360, PS3, Nintendo Switch) where instant JIT responsiveness and strong vector/register optimization both matter.

### B. Direct Binary SPIR-V / DXIL Shader Emission (`Nitro.Gfx::BinaryShaderEmitter`)
- **Originated in:** `src/xenia/gpu/spirv_builder.*`, `spirv_shader_translator*`, `dxbc_shader_translator*`.
- **Why Universal:** Eliminates runtime text-shader generation (`GLSL`/`HLSL`) and external text-parser latency (`glslang`) by compiling `Nitro.Gfx::ShaderIR` **directly into binary SPIR-V** (Vulkan) or **DXBC/DXIL** (D3D12), slashing pipeline compilation stutter across **all** programmable-shader consoles (Xbox 360, PS3, Original Xbox, Switch).

### C. Paged GPU `SharedMemory` Mirror (`Nitro.Gfx::GpuSharedMemory`)
- **Originated in:** `src/xenia/gpu/shared_memory.*`, `d3d12_shared_memory.*`, `vulkan_shared_memory.*`.
- **Why Universal:** Generalizes UMA memory mirroring across **Xbox 360 (512 MB)**, **Original Xbox (64 MB)**, **PS3 RSX IOIF (256 MB)**, and **Nintendo Switch (4 GB)**: a sparse/paged GPU `ByteAddressBuffer` / `VkBuffer` kept coherent with host RAM via OS write-watch dirty pages, allowing translated GPU shaders to perform arbitrary vertex/texture fetches and `memexport`/SSBO writebacks cleanly.

### D. Multi-Heap Virtual-to-Physical Aliasing (`Nitro.Memory::MultiHeapArena`)
- **Originated in:** `src/xenia/memory.h` (`virtual_membase_` + `physical_membase_` + `VirtualHeap` / `PhysicalHeap`).
- **Why Universal:** Formalizes how Nitro's `VirtualMemoryArena` manages multiple overlapping virtual page-size windows (`4 KB` / `64 KB` / `16 MB`) over a single OS physical backing section (`CreateFileMapping` / `MapViewOfFileEx`), serving Xbox 360, PS3, GC/Wii, and Switch through one unified API.

### E. Reusable PowerPC64 Frontend (`Nitro.Jit::PowerPcFrontend`)
- **Originated in:** `src/xenia/cpu/ppc/` (combined with Dolphin's `PPCAnalyst` and RPCS3's `PPUTranslator`).
- **Why Universal:** Three of Nitro Console's 8 target consoles are **Big-Endian PowerPC** (**GameCube/Wii** 32-bit, **PS3** 64-bit, **Xbox 360** 64-bit). Sharing a single clean-room PowerPC decoder, flag-liveness analyzer, and HIR lifter across all three eliminates massive engineering duplication.

---

## 2. Shared Category 3 — Universal Optimization Infrastructure

### A. `ContextPromotionPass` & `MemorySequenceCombinationPass`
- Automatically collapses repeated guest-register-struct loads/stores and adjacent unaligned/big-endian memory accesses into single host register/SIMD operations inside `Nitro.Jit.HIR`.

### B. Rasterizer Ordered Views (ROV) / Fragment Shader Interlock (`Nitro.Gfx::RovSupport`)
- Enables pixel-accurate emulation of exotic on-die console framebuffers (**Xbox 360 10 MB EDRAM**, **PS2 4 MB GS eDRAM**, **GameCube/Wii 2 MB EFB**) inside modern D3D12/Vulkan pixel shaders whenever host fixed-function render targets cannot express console blending or tile aliasing.

---

## 3. Cumulative Nitro Universal Framework Matrix (7 Consoles / 8 Hardware Families)

| Framework Layer | Cumulative Shared Capabilities (PS1, PS2, PS3, PSP, GC/Wii, Xbox, Xbox 360) |
| :--- | :--- |
| **Lifecycle** | `IConsoleCore` C ABI + Zero-Singleton `ConsoleSession` injection |
| **CPU / Execution** | `Nitro.Jit.IR` + **`Nitro.Jit.HIR` (13-Pass SSA)** + `PowerPcFrontend` + `FastmemBackpatcher` + `BlockShadow` + `LlvmAotCache` + `HypervisorBackend` (WHPX) |
| **Memory & Bus** | `VirtualMemoryArena` (**Multi-Heap Virtual+Physical** / Masked / Dual-Sudo / Dual-BAT / WHPX) + `MmioBus` + `PciBus` + `ReservationTable` |
| **Timing & Sync** | `MultiClockScheduler` (Cycle) + `HostTimebase` (QPC / raw `RDTSC`) + `GpuSyncBarrier` |
| **Graphics** | `Nitro.Gfx` (Vulkan/D3D12) + **`BinaryShaderEmitter` (Direct SPIR-V/DXBC)** + **`GpuSharedMemory` + ROV** + `VertexJit` + Hybrid UberShaders & `AsyncShaderCompiler` |
| **OS, Audio & Media** | `HandleTable` + `VfsManager` + `StateSerializer` + `RewindRingBuffer` + `Nitro.Audio` (WASAPI/XAudio2/Cubeb) + `DiscIO` + `BlockDevice` |
