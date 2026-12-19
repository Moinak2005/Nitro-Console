# 08 — Universal Components Extraction (Category 1 & Shared Category 3)

This document classifies every architectural principle from Dolphin that belongs in **Nitro Console's shared Universal Emulation Framework**—building cumulatively across **PS1 (DuckStation) → PS2 (PCSX2) → PS3 (RPCS3) → PSP (PPSSPP) → GameCube/Wii (Dolphin)**.

---

## 1. Category 1 — Universal Infrastructure Additions

### A. Zero-Singleton Instance Injection (`Nitro.Core::ConsoleSession`)
- **Originated in:** Dolphin's `Core::System&` dependency-injection architecture (`MemoryManager(Core::System&)`, `GPFifoManager(Core::System&)`, `FifoManager(Core::System&)`).
- **Why Universal:** Eliminates static global variables across every console profile, guaranteeing clean session startup/teardown, deterministic unit testing, and strict isolation when Nitro Console switches between consoles (e.g., GameCube → PS3 → PSP).

### B. BAT/MMU-Mirrored Dual 4 GB Virtual Arena (`Nitro.Memory::VirtualMemoryArena`)
- **Originated in:** `Source/Core/Core/HW/Memmap.h` (`m_physical_base` + `m_logical_base`).
- **Why Universal:** Completes Nitro's `VirtualMemoryArena` modes so a single shared OS memory manager supports:
  1. Flat 4 GB fastmem (PS1, PS2)
  2. Masked high-bit aliasing (PSP)
  3. Dual Guest+Sudo write-watch views (PS3)
  4. **Dual Physical + Logical MMU/BAT views** (GameCube, Wii, and future MMU consoles)

### C. Templated MMIO Dispatch Table (`Nitro.Memory::MmioBus`)
- **Originated in:** `Source/Core/Core/HW/MMIOHandlers.h` (`DirectRead`, `DirectWrite`, `ComplexRead`, `ComplexWrite`).
- **Why Universal:** Every bare-metal or hybrid MMIO console (PS1, PS2, GameCube, Wii, Original Xbox) needs clean, zero-boilerplate 8/16/32-bit register routing with automatic read/write handler dispatch.

### D. Unified Multi-API Graphics RHI (`Nitro.Gfx::AbstractGfx`)
- **Originated in:** `Source/Core/VideoCommon/AbstractGfx.h` + `VideoBackends/{Vulkan,D3D12}`.
- **Why Universal:** Validates a crisp separation between **console-agnostic GPU primitives** (`AbstractFramebuffer`, `AbstractPipeline`, `AbstractShader`, `AbstractTexture`, `AbstractStagingTexture`, `AsyncShaderCompiler`) and console-specific renderers.

### E. Dual-Core FIFO Sync Contract (`Nitro.Sync::GpuSyncBarrier`)
- **Originated in:** `Source/Core/VideoCommon/Fifo.h` (`FifoManager`, `SyncGPUReason`).
- **Why Universal:** Standardizes how asynchronous GPU threads synchronize back to CPU threads on readback hazards (EFB/VRAM pokes, occlusion/bounding-box queries, buffer wraparound, VBlank flips) while preserving a **Single-Core Deterministic Mode** toggle for testing/TAS/rewind.

---

## 2. Shared Category 3 — Universal Optimization Infrastructure

### A. Hybrid UberShaders + `AsyncShaderCompiler` (`Nitro.Gfx::HybridShaderPipeline`)
- **Originated in:** `UberShaderVertex`, `UberShaderPixel`, `AsyncShaderCompiler`, `ShaderCache`.
- **Why Universal:** Directly unifies Dolphin's Hybrid UberShaders and RPCS3's `ShaderInterpreter` into one shared `Nitro.Gfx` mechanism: **never stall the render thread on PSO compilation**—draw immediately with an interpretive fallback shader while background workers compile and hot-swap the specialized pipeline.

### B. VEH Fastmem JIT Backpatching (`Nitro.Jit::FastmemBackpatcher`)
- **Originated in:** `Core/MemTools.cpp` + `Jit64::HandleFault()` → `BackPatch()`.
- **Why Universal:** Upgrades Nitro's fastmem across **all** x64 JIT cores (PS1, PS2, PSP, GC/Wii, Xbox, Xbox 360): emit optimistic 1-instruction memory accesses and patch only the rare PCs that actually touch MMIO or unmapped regions into slow trampolines on first fault.

### C. Shared PowerPC Frontend & Liveness Analyzer (`Nitro.Jit::PowerPcAnalyst`)
- **Originated in:** `Source/Core/Core/PowerPC/PPCAnalyst.{h,cpp}`.
- **Why Universal:** Three of Nitro Console's target consoles use IBM PowerPC CPUs (**GameCube/Wii** 32-bit Gekko/Broadway, **PS3** 64-bit Cell PPU, **Xbox 360** 64-bit Xenon). Sharing CR/XER flag-liveness analysis and big-endian `movbe` load/store lowering eliminates massive duplicated effort across all three profiles.

---

## 3. Cumulative Nitro Universal Framework Matrix (PS1 → PS2 → PS3 → PSP → GC/Wii)

| Framework Layer | Cumulative Shared Capabilities (5 Consoles / 6 Hardware Families) |
| :--- | :--- |
| **Lifecycle** | `IConsoleCore` C ABI + Zero-Singleton `ConsoleSession` injection (`Core::System&` pattern) |
| **Memory** | `VirtualMemoryArena` (Flat / Masked / Dual Guest+Sudo / Dual Physical+Logical BAT) + `MmioBus` + `SoftwareTlb` + `ReservationTable` |
| **CPU / JIT** | `Nitro.Jit.IR` + `FastmemBackpatcher` (VEH) + `BlockShadow` + `PowerPcAnalyst` + `LlvmAotCache` + `MultiIsa` SIMD |
| **Timing & Sync** | `MultiClockScheduler` (Fractional `usToCycles` + integer `TIMER_RATIO`) + `HostTimebase` + `GpuSyncBarrier` (Single/Dual-Core) |
| **Graphics** | `Nitro.Gfx` (`AbstractGfx` Vulkan/D3D12) + `VertexJit` + `ShaderWriter` + `ShaderIR` + **Hybrid UberShaders & `AsyncShaderCompiler`** + `TextureCache`/CLUT |
| **OS, Audio & State** | `HandleTable` + `VfsManager` + `StateSerializer` + `RewindRingBuffer` + `Nitro.Audio` (WASAPI/Cubeb + Resampler) + `DiscIO` (`ISO`/`CHD`/`RVZ`) |
