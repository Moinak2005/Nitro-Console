# 08 — Universal Components Extraction & Final 8-Console Synthesis (Category 1 & Shared Category 3)

This document completes **Category 1 & Shared Category 3 extraction** across **all 8 researched emulators** (DuckStation, PCSX2, RPCS3, PPSSPP, Dolphin, xemu, Xenia, and Lichii), establishing the **Final Universal Emulation Framework Specification for Nitro Console**.

---

## 1. Final Additions from Lichii (Nintendo Switch)

### A. 39-Bit (512 GB) Sparse Virtual Arena (`Nitro.Memory::VirtualMemoryArena`)
- **Originated in:** `src/core/device_memory.h` (`Common::HostMemory` + `DeviceMemoryManager`).
- **Why Universal:** Extends Nitro's `VirtualMemoryArena` from 32-bit (4 GB) consoles to 64-bit guest address spaces (39-bit / 512 GB sparse reservations via Windows `VirtualAlloc2` / `MapViewOfFile3` placeholders) while reusing the exact same VEH write-watch dirty-page tracker (`GpuDirtyMemoryManager`).

### B. Standalone SSA Shader Recompiler with Vendor Workaround Passes (`Nitro.Gfx::ShaderRecompiler`)
- **Originated in:** `src/shader_recompiler/` (`ssa_rewrite_pass`, `global_memory_to_storage_buffer_pass`, `lower_fp16_to_fp32`, `lower_int64_to_int32`, `vendor_workaround_pass`, direct `spirv/` emitter).
- **Why Universal:** Unifies Xenia's direct binary SPIR-V/DXBC emission and Lichii's modular SSA IR passes into Nitro's shared `Nitro.Gfx::ShaderRecompiler`—allowing PS3 (RSX), Original Xbox (NV2A), Xbox 360 (Xenos), and Switch (Maxwell) to each supply a compact microcode frontend while sharing all optimization, portability-lowering, vendor-workaround, and binary SPIR-V/DXIL emission passes!

### C. Capability-Based IPC & Service Bus (`Nitro.Kernel::IpcDispatcher`)
- **Originated in:** `src/core/hle/kernel/k_handle_table.h`, `k_address_arbiter.h`, `service/cmif_serialization.h`.
- **Why Universal:** Complements Nitro's `HandleTable` and `VfsManager` with a clean futex-backed `AddressArbiter` and structured IPC request/response marshalling reusable across Switch (CMIF), Wii (WII_IPC), PS3 (Lv2 event queues), and Xbox 360 (NT objects).

### D. AOT Module Pre-Compilation Cache (`Nitro.Jit::AotPrecompiler`)
- **Originated in:** Lichii commit `2dada099` (AArch64 AOT pre-compilation on x64) + RPCS3 PPU LLVM AOT cache.
- **Why Universal:** Pre-compiling immutable executable modules (`EBOOT.BIN`, `.xex`, `.nso`) ahead of guest startup eliminates in-game JIT compilation hitching across all modern 64-bit consoles.

---

## 2. Final 8-Console Nitro Universal Emulation Framework Matrix

| Shared Nitro Framework Layer | Core Shared Abstractions | Consoles Served |
| :--- | :--- | :--- |
| **1. Session & Host ABI (`Nitro.Core`)** | `IConsoleCore` C ABI + Zero-Singleton `ConsoleSession` (Dolphin pattern) — **only 1 console profile loads per session** | **All 8** (PS1, PS2, PS3, PSP, GC/Wii, Xbox, X360, Switch) |
| **2. Memory & Bus (`Nitro.Memory`, `Nitro.Bus`)** | `VirtualMemoryArena` (Flat 4 GB / Masked 1 GB / Dual Guest+Sudo / Dual Phys+BAT / Multi-Heap / 39-Bit Sparse 512 GB / WHPX GPA) + VEH `FastmemBackpatcher` + `MmioBus` + `PciBus`/`PortIoBus` + `ReservationTable` (128B LL/SC) | **All 8** |
| **3. CPU & JIT (`Nitro.Jit`, `Nitro.Cpu`)** | 3-Tier Execution: (a) **`Nitro.Jit.IR`** (linear fast JIT + `BlockShadow`), (b) **`Nitro.Jit.HIR`** (13-pass SSA + shared `PowerPcFrontend` + `AArch64Frontend` + `AotPrecompiler`), (c) **`Nitro.Jit.Llvm`** (AOT cache), plus **`HypervisorBackend` (WHPX)** | **All 8** |
| **4. Graphics (`Nitro.Gfx`)** | Thin Vulkan + D3D12 RHI (`AbstractGfx`) + **`ShaderRecompiler`** (SSA IR + vendor workarounds + direct binary SPIR-V/DXBC) + **`ShaderWriter`** (fixed-function) + **Hybrid UberShaders & `AsyncShaderCompiler`** + `VertexJit` + `GpuSharedMemory` + ROV + `TextureCache`/CLUT + Compute Deswizzle | **All 8** |
| **5. Timing & Sync (`Nitro.Timing`, `Nitro.Sync`)** | Dual-Pillar Engine: **`MultiClockScheduler`** (deterministic fractional cycles + `GpuSyncBarrier`) & **`HostTimebase`** (wall-clock QPC/RDTSC + futex `AddressArbiter` + `SpscRingBuffer`) | **All 8** |
| **6. OS, Audio, Input & State (`Nitro.Kernel`, `Nitro.Audio`, `Nitro.Input`, `Nitro.State`, `Nitro.Media`)** | `HandleTable`, `VfsManager`, `be_t`/`le_t`, `StateSerializer` + `RewindRingBuffer`, `Nitro.Audio` (WASAPI/XAudio2/Cubeb + Resampler), `Nitro.Input` (XInput/SDL/HID), `DiscIO` (`ISO`/`CHD`/`CSO`/`RVZ`) + `BlockDevice` (Virtual HDD) | **All 8** |
