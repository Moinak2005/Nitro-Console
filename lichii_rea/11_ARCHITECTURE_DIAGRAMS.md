# 11 — Architecture Diagrams (Lichii & Final 8-Console Nitro Console Architecture)

## 1. Nintendo Switch Hardware & Lichii Execution Topology

```mermaid
flowchart TB
    subgraph Host["Host OS Native Multithreaded Execution (19.2 MHz CNTPCT_EL0)"]
        CPU["4x / 6x Cortex-A57 Threads (ARMv8-A AArch64 + NEON)\nDynarmic JIT + x64 AOT Precompile / NCE"]
        GPU["Maxwell GPU & Split Thread\nDMA Pusher + MME Macro JIT + Maxwell3D / KeplerCompute"]
        AUD["ADSP Audio Thread (5 ms / 240-sample @ 48 kHz)\nAudioRenderer + Opus -> Cubeb / SDL2"]
    end

    subgraph HOS["Horizon OS HLE Microkernel & CMIF Services"]
        KRN["SVCs | KProcess | KThread | KHandleTable | KAddressArbiter"]
        SVC["CMIF Services: nvdrv | vi | hid | audren | fs | am | acc"]
    end

    subgraph Mem["Dual Virtual Memory Architecture (4 GB Backing DRAM)"]
        CPU_VA["39-Bit CPU Virtual Arena (512 GB Sparse Fastmem)\nVEH Write-Watch -> GpuDirtyMemoryManager"]
        GPU_VA["40-Bit Maxwell GMMU Virtual Space\nPitch-Linear & Block-Linear (GOB) Tiling"]
        DRAM["DeviceMemory (4 GB LPDDR4 Backing @ 0x80000000)"]
    end

    CPU -->|"SVC"| KRN
    KRN -->|"CMIF IPC"| SVC
    CPU <-->|"Zero-Branch Fastmem"| CPU_VA
    CPU_VA --> DRAM
    SVC -->|"nvdrv GPFIFO"| GPU
    SVC -->|"audren Cmds"| AUD
    GPU <-->|"40-Bit GMMU"| GPU_VA
    GPU_VA --> DRAM
    GPU -->|"shader_recompiler -> SPIR-V"| VK["Vulkan Renderer + Async Shader Cache v2"]
```

---

## 2. Standalone SSA Shader Recompiler Pipeline (`src/shader_recompiler/`)

```mermaid
flowchart LR
    SASS["Maxwell 64-Bit SASS\nMicrocode + Program Header"] --> FE["Shader Frontend\nDecode & Control Flow"]
    FE --> SSA["ssa_rewrite_pass\nSSA Intermediate Representation"]
    SSA --> OPT["Optimization & Portability Passes\nConstProp | DCE | GlobalMem->SSBO\nLower FP16/FP64/INT64 | TexturePass"]
    OPT --> VEND["vendor_workaround_pass\nNVIDIA / AMD / Intel Quirks"]
    VEND -->|"Vulkan Primary"| SPIRV["Direct Binary SPIR-V\nEmitter (Zero glslang)"]
    VEND -->|"OpenGL Fallback"| GLSL["GLSL / GLASM Emitter"]
    SPIRV --> CACHE["shader_cache_v2\nAsync Worker Pool + Disk Cache"]
```

---

## 3. Complete Final Nitro Console Universal Emulation Architecture (All 8 Consoles)

```mermaid
flowchart TB
    APP["Existing Nitro Console Windows Application (C# / .NET)\nExisting UI | Existing Game Library | Existing Console Selector"]
    ABI["IConsoleCore C ABI (Dynamic On-Demand Loader — Only 1 Profile Active per Session)"]

    subgraph UEF["Nitro Universal Emulation Framework (Shared Native C++20)"]
        CORE["Nitro.Core: Zero-Singleton ConsoleSession | Logging | Profiling | Save-State & Rewind"]
        CPU["Nitro.Jit & Nitro.Cpu: Linear IR + 13-Pass SSA HIR + PowerPcFrontend + AArch64Frontend + LlvmAotCache + WHPX Hypervisor"]
        MEM["Nitro.Memory & Nitro.Bus: VirtualMemoryArena (4GB/Masked/Dual-Sudo/Dual-BAT/MultiHeap/512GB Sparse/WHPX) + MmioBus + PciBus + ReservationTable"]
        TIM["Nitro.Timing & Nitro.Sync: MultiClockScheduler (Cycle) + HostTimebase (Wall-Clock) + GpuSyncBarrier + AddressArbiter"]
        GFX["Nitro.Gfx: AbstractGfx (Vulkan/D3D12) + ShaderRecompiler (Direct SPIR-V/DXBC) + Hybrid UberShaders + VertexJit + GpuSharedMemory + ROV"]
        SYS["Nitro.Kernel, Audio, Input & Media: HandleTable + VfsManager + IpcDispatcher + Nitro.Audio (WASAPI/XAudio2/Cubeb) + Nitro.Input + DiscIO/BlockDevice"]
    end

    subgraph PROFILES["8 Isolated Console Hardware Profiles (Clean-Room Independent Implementations)"]
        PS1["Nitro.PS1\nR3000A + GTE + GPU + SPU"]
        PS2["Nitro.PS2\nEE + VU0/1 + IOP + GS + SPU2"]
        PS3["Nitro.PS3\nCell PPU/6xSPU + RSX + Lv2"]
        PSP["Nitro.PSP\nAllegrex + VFPU + GE + HLE"]
        GCW["Nitro.GCWii\nGekko/Broadway + GX/TEV + DSP + IOS"]
        XBX["Nitro.Xbox\nWHPX x86 + NV2A + MCPX + DSP56300"]
        X360["Nitro.Xbox360\nXenon VMX128 + Xenos EDRAM + XMA"]
        NSW["Nitro.Switch\nAArch64 + Maxwell/GMMU + Horizon OS + ADSP"]
    end

    APP --> ABI
    ABI --> PS1 & PS2 & PS3 & PSP & GCW & XBX & X360 & NSW
    PS1 & PS2 & PS3 & PSP & GCW & XBX & X360 & NSW --> UEF
```
