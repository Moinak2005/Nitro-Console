# 08 — Universal Components Extraction (Category 1 & Shared Category 3)

This document classifies every architectural principle from xemu that belongs in **Nitro Console's shared Universal Emulation Framework**—building cumulatively across **PS1 → PS2 → PS3 → PSP → GameCube/Wii → Original Xbox**.

---

## 1. Category 1 — Universal Infrastructure Additions

### A. Hardware Hypervisor CPU Backend (`Nitro.Cpu::HypervisorBackend` — Windows WHPX)
- **Originated in:** `accel/accel-system.c` + WHPX/MSHV/KVM/HVF vCPU execution model.
- **Why Universal:** Any x86-based console (Original Xbox, arcade x86 boards like Chihiro/Lindbergh) running on Windows x86-64 can execute guest CPU instructions directly on host silicon via Microsoft's built-in **Windows Hypervisor Platform (`WHPX` — `WinHvPlatform.dll`)** instead of maintaining a software x86 JIT.
- **Nitro Abstraction:** Expose a clean `IHypervisorPartition` interface inside `Nitro.Cpu` wrapping `WHvCreatePartition`, `WHvMapGpaRange`, `WHvRunVirtualProcessor`, and MMIO/PIO exit routing straight into Nitro's existing `MmioBus`.

### B. Port I/O & PCI Bus Abstraction (`Nitro.Bus::PciBus` + `PortIoBus`)
- **Originated in:** `hw/xbox/xbox_pci.{h,c}` and standard x86 `IN`/`OUT` routing.
- **Why Universal:** Reused by PC-derived console hardware (Original Xbox, Sega Chihiro) for clean BAR mapping (`BAR0` MMIO, `BAR1` framebuffer aperture), PCI config-space enumeration (`0xCF8`/`0xCFC`), and legacy IRQ routing.

### C. UMA Dirty-Page Surface Tracker (`Nitro.Gfx::UmaSurfaceCache`)
- **Originated in:** `hw/xbox/nv2a/pgraph/surface.h` + `pgraph/vk/surface-compute.c` (and reinforced by RPCS3's RSX surface cache).
- **Why Universal:** Unified-Memory-Architecture consoles (Original Xbox, PS3 RSX IOIF, Xbox 360, Nintendo Switch) all need fast CPU-write dirty-page tracking (`VirtualProtect` / WHPX dirty-bitmap) paired with GPU compute shaders (`surface-compute`) for format conversion and morton deswizzling.

### D. Virtual Disk & Optical Image Abstraction (`Nitro.Media::BlockDevice`)
- **Originated in:** xemu's IDE HDD (`qcow2`/raw FATX) + DVD-ROM (`.xiso`) block layer.
- **Why Universal:** Complements Nitro's existing `ISO`/`CSO`/`CHD`/`RVZ` optical readers with read/write virtual hard-disk block storage (needed for Original Xbox FATX HDD, PS2 HDD, and Xbox 360 virtual HDD).

---

## 2. Shared Category 3 — Universal Optimization Infrastructure

### A. Zero-Overhead Native Virtualization (`WHPX` EPT Fast-Path)
- Eliminates 100% of CPU instruction decoding, JIT compilation, and software TLB overhead for x86 guests—freeing host CPU budget entirely for NV2A GPU rendering and MCPX APU DSP56300 synthesis.

### B. GPU Compute Surface Deswizzling (`Nitro.Gfx::ComputeSurfaceOps`)
- Offloads morton swizzle/deswizzle and packed pixel format conversion (`surface-compute.c`) from CPU SIMD to Vulkan/D3D12 compute shaders—reusable across Original Xbox NV2A, PS3 RSX, GameCube/Wii GX, and Xbox 360 Xenos.

---

## 3. Cumulative Nitro Universal Framework Matrix (6 Consoles / 7 Hardware Families)

| Framework Layer | Cumulative Shared Capabilities (PS1, PS2, PS3, PSP, GC/Wii, Original Xbox) |
| :--- | :--- |
| **Lifecycle** | `IConsoleCore` C ABI + Zero-Singleton `ConsoleSession` injection |
| **CPU / Execution** | `Nitro.Jit.IR` + `FastmemBackpatcher` + `BlockShadow` + `PowerPcAnalyst` + `LlvmAotCache` + **`HypervisorBackend` (WHPX)** |
| **Memory & Bus** | `VirtualMemoryArena` (Flat / Masked / Dual-Sudo / Dual-BAT / WHPX GPA) + `MmioBus` + **`PciBus` / `PortIoBus`** + `ReservationTable` |
| **Timing & Sync** | `MultiClockScheduler` (Cycle) + `HostTimebase` (Wall-clock / Hypervisor) + `GpuSyncBarrier` |
| **Graphics** | `Nitro.Gfx` (`AbstractGfx` Vulkan/D3D12) + `VertexJit` + `ShaderWriter` + `ShaderIR` + **Hybrid UberShaders / `AsyncShaderCompiler`** + **`UmaSurfaceCache` & Compute Deswizzle** |
| **OS, Audio & Media** | `HandleTable` + `VfsManager` + `StateSerializer` + `RewindRingBuffer` + `Nitro.Audio` + `DiscIO` + **`BlockDevice` (Virtual HDD)** |
