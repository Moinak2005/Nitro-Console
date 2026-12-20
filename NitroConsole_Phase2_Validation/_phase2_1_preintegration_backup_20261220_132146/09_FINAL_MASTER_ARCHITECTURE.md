# 09 — Final Approved Master Architecture (Nitro Console — Post-Validation)

**Status:** Phase 2 Validated Specification (Incorporating All Phase 1 Corrections A–F & Feasibility Labels)
**Host Application:** Existing Nitro Console Windows Application (C# / .NET — UI, Library & Console Selector Unchanged)
**Core Runtime:** Shared Native C++20 `NitroCore` Framework + 8 Independent On-Demand Console Hardware Profiles

---

## 1. Core Architectural Mandate

Nitro Console is a **single Windows application** powered by its own independent native C++20 emulation framework (`NitroCore`) and isolated console hardware profile DLLs—never launching external emulator executables and never pretending disparate console hardware shares one identical CPU, GPU, or memory implementation.

> **Session Isolation Rule:** *Only the selected console profile DLL is loaded into memory during an emulation session. Other profile DLLs remain installed but unloaded.*

---

## 2. Validated Master System Architecture Diagram

```mermaid
flowchart TB
    subgraph HOST["Existing Nitro Console Application (C# / .NET Windows — UI Unchanged)"]
        UI["Existing UI | Game Library | Console Selector"]
        SVC["Headless Services (Lichii Pattern)\n3-Tier Switchable Config | FirmwareManager | ContentManager | ModManager"]
        ABI["Stable Versioned IConsoleCore C ABI (HWND Viewport + EmuThread)"]
    end

    subgraph NITROCORE["NitroCore — Shared Native C++20 Universal Framework (Zero-Singleton ConsoleSession)"]
        MEM["Memory & Bus Primitives\nSharedMemorySection | VirtualAddressSpace | VEH FaultInterceptor | MmioBus | PciBus"]
        CPU["CPU & JIT Toolkit (Opt-In Layers)\nLinear IR | SSA HIR | LLVM AOT | x64/AVX2 Emitters | CodeCache | ExclusiveMonitorFramework"]
        GFX["Capability-Based Graphics RHI (Nitro.Gfx)\nVulkan & D3D12 | GfxCapabilities | AsyncPipelineCompiler | ShaderIR/Writer | VertexJit | SoftwareFramePresenter"]
        TIM["Dual-Pillar Timing & Sync\nCycleEventScheduler | HostWallClock | GpuSyncBarrier | Futex Wait"]
        IO["Audio, Input, State & Media\nWASAPI/XAudio2/Cubeb | XInput/HID/SDL | StateSerializer/Rewind | VfsMountTable | DiscIO/BlockDevice"]
    end

    subgraph PROFILES["8 Independent Console Hardware Profiles (Only 1 Loaded in Memory per Session)"]
        PS1["Nitro.PS1\nR3000A + GTE + GPU/SW + SPU"]
        PS2["Nitro.PS2\nR5900 + microVU + GS/SW + IOP"]
        PS3["Nitro.PS3\nCell PPU + 6x SPU/MFC + RSX + Lv2"]
        PSP["Nitro.PSP\nAllegrex + VFPU + GE/SW + HLE"]
        GCW["Nitro.GCWii\nGekko/Broadway + GX/TEV + DSP + IOS"]
        XBX["Nitro.Xbox\nx86 PIII (Spike) + NV2A + MCPX/DSP56300"]
        X360["Nitro.Xbox360\nXenon VMX128 + Xenos EDRAM + XMA"]
        NSW["Nitro.Switch (Tegra X1 Only)\n4-Core ARMv8 + Maxwell/GMMU + Horizon OS"]
    end

    UI --> SVC --> ABI
    ABI --> PS1 & PS2 & PS3 & PSP & GCW & XBX & X360 & NSW
    PS1 & PS2 & PS3 & PSP & GCW & XBX & X360 & NSW --> NITROCORE
```

*(Note: Experimental Switch 2 / NX2 support — 6+ cores and TU104/GA10x MME — is explicitly separated into a future `Nitro.Switch2` research track and excluded from `Nitro.Switch`.)*

---

## 3. Summary of Validated Design Decisions

1. **Application & UI Integration (`07_NATIVE_HOST_INTEGRATION.md`):** Preserve the existing C#/.NET UI; bridge via versioned `IConsoleCore` C ABI + `HWND` swapchain hosting + dedicated `EmuThread` + Lichii-derived 3-tier `SwitchableSetting` config and headless content/firmware managers.
2. **Strict `NitroCore` Boundaries (`02_SHARED_CORE_DESIGN.md`):** Zero static mutable globals (`ConsoleSession` owns all runtime state); `NitroCore` provides OS/memory/compiler/RHI/timing/audio/input/storage primitives only—never guest ISAs, memory maps, or GPU semantics.
3. **Modular 3-Layer CPU Execution (`03_CPU_EXECUTION_DESIGN.md`):** Independent CPU-specific frontends for every processor; opt-in Linear IR, SSA HIR, LLVM AOT, or specialized compilers (`microVU`, DSP JITs); configurable `ExclusiveMonitorFramework` (no fixed 128-byte assumption); and a dedicated **Pre-Implementation Spike** comparing x86 Interpreter vs. x86 JIT vs. `WHPX`/`MSHV` for Original Xbox.
4. **Composable Memory & Bus Primitives (`04_MEMORY_AND_BUS_DESIGN.md`):** `SharedMemorySection` + `VirtualAddressSpace` + `FaultInterceptor` in `NitroCore`, while each console owns its exact address map, MMU/BAT/GMMU, and DMA topology.
5. **Capability-Based `Nitro.Gfx` (`05_GRAPHICS_AND_SHADER_DESIGN.md`):** Vulkan & D3D12 RHI with explicit `GfxCapabilities` querying (ROV, interlock, bindless, FP16/INT64), per-console GPU semantics, and first-class **Software Renderer / Accuracy Fallbacks** via `SoftwareFramePresenter`.
6. **Honest Boot/Firmware & 5-Layer Legal Governance (`06_CONSOLE_PROFILE_DESIGN.md`, `08_IMPLEMENTATION_FEASIBILITY.md`):** Exact per-console user-supplied firmware/key requirements documented transparently; clean-room implementation backed by 5-layer license/dependency auditing and formal legal review.

---

## 4. Implementation-Ready Phased Roadmap

1. **Phase 3A — `NitroCore` Foundation & First Profile (`Nitro.PS1`):**
   - Implement `nitro_core_abi.h`, C# `IConsoleCore` interop, `ConsoleSession`, 3-tier `ConfigService`, `Nitro.Memory` primitives, `CycleEventScheduler`, `Nitro.Gfx` (Vulkan/D3D12 + `SoftwareFramePresenter`), `Nitro.Audio`, and **`Nitro.PS1`** (interpreter + `Nitro.Jit.IR` + HW/SW GPU + SPU) as the end-to-end vertical slice validating zero-leak session lifecycle.
2. **Phase 3B — Handheld & 128-Bit Profiles (`Nitro.PSP` → `Nitro.PS2`):**
   - Prove `BlockShadow`, `VertexJit`, `ShaderWriter`, `StateSerializer`/Rewind (`Nitro.PSP`), then add dedicated `microVU` JIT, `SpscRingBuffer` (MTGS/MTVU), and AVX2 Software GS (`Nitro.PS2`).
3. **Phase 3C — PowerPC, Hypervisor Spike & Modern Shaders (`Nitro.GCWii` → `Nitro.Xbox` → `Nitro.Xbox360`):**
   - Execute the **Xbox CPU Spike** (x86 JIT vs. `WHPX`/`MSHV`) and **ROV/Interlock Spike**; build `Nitro.Jit.HIR`, Hybrid UberShaders, `Nitro.GCWii`, `Nitro.Xbox`, and `Nitro.Xbox360`.
4. **Phase 3D — Asymmetric & ARMv8 64-Bit Profiles (`Nitro.PS3` → `Nitro.Switch`):**
   - Add `LlvmAotCache`, `ExclusiveMonitorFramework` (128B Cell + 64B ARMv8), independent PS3 PPU + 6× SPU pipelines, and Tegra X1 `Nitro.Switch` (4 cores `0..3`, Maxwell GM20B, 39-bit CPU / 40-bit GPU MMU).
