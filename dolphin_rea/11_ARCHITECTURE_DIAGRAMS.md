# 11 — Architecture Diagrams (Dolphin & Nitro Console GC/Wii Profile)

## 1. GameCube / Wii Hardware & Dolphin Execution Topology

```mermaid
flowchart TB
    subgraph CoreSys["Core::System (Zero-Singleton Root)"]
        CPU["Gekko (486 MHz) / Broadway (729 MHz)\nPowerPC 750 + Paired Singles (Jit64)"]
        TIM["CoreTiming (TIMER_RATIO = 12)\n40.5 / 60.75 MHz TimeBase"]
        MMIO["Flipper / Hollywood MMIO\nPI | VI | MI | AI | DI | EXI | SI"]
        DSP["Macronix 16-bit DSP (81 MHz)\nDSPHLE (AX/Zelda) or DSPLLE JIT + 16 MB ARAM"]
        IOS["Wii Starlet ARM926EJ-S (Wii Only)\nHLE IOS::EmulationKernel (WII_IPC)"]
    end

    subgraph Mem["Dual 4 GB Virtual Arena (MemoryManager)"]
        PHYS["Physical View (m_physical_base)\nMEM1 (24 MB) + MEM2 (64 MB Wii)"]
        LOG["Logical View (m_logical_base)\nDynamic DBAT Mirrors + VEH Backpatch"]
    end

    subgraph GPU["Dual-Core GPU Thread (FifoManager)"]
        PIPE["Write Gather Pipe (0x0C008000)\n32-Byte Burst -> GX FIFO Ring"]
        GX["CP / XF / BP (16-Stage TEV)\nVertexLoaderX64 + Hybrid UberShaders"]
        RHI["AbstractGfx (Vulkan / D3D12 / D3D11 / Metal)"]
    end

    CPU <-->|"movbe Fastmem"| LOG
    CPU -->|"32B Burst"| PIPE
    CPU <-->|"MMIO / IRQs"| MMIO
    CPU <-->|"WII_IPC"| IOS
    TIM --> CPU & MMIO & DSP & IOS
    MMIO <--> DSP
    PIPE --> GX
    GX <-->|"EFB / XFB / Textures"| PHYS
    GX -->|"SyncGPUReason"| CPU
    GX --> RHI
```

---

## 2. Hybrid UberShader & Async Pipeline Compilation Flow

```mermaid
flowchart LR
    GX["GX Draw Call\n(Active XF + 16-Stage TEV State)"] --> CACHE{"ShaderCache\nSpecialized UID Hit?"}
    CACHE -->|"Hit"| SPEC["Bind Specialized Pipeline\n(Peak GPU Speed)"]
    CACHE -->|"Miss"| UBER["Bind Precompiled UberShader\n(Zero Stutter Immediate Draw)"]
    CACHE -->|"Miss (Async)"| WORK["AsyncShaderCompiler\nWorker Thread Pool"]
    WORK --> GEN["VertexShaderGen +\nPixelShaderGen (GLSL/HLSL)"]
    GEN --> COMP["glslang / DXC ->\nCompile Specialized PSO"]
    COMP -->|"Hot-Swap Ready"| CACHE
    UBER --> EFB["Render to Virtual EFB\n(2 MB + BoundingBox SSBO)"]
    SPEC --> EFB
    EFB --> XFB["EFB-to-XFB Copy ->\nVI Scanout & Present"]
```

---

## 3. Dual-View Physical + BAT-Mirrored Logical Fastmem & VEH Backpatching

```mermaid
sequenceDiagram
    participant JIT as PowerPC Jit64
    participant LOG as m_logical_base (4 GB)
    participant VEH as MemTools VEH Handler
    participant MMIO as MMIO::Mapping

    JIT->>LOG: movbe eax, [m_logical_base + 0x80001234]
    Note over JIT,LOG: Direct RAM Hit (DBAT mapped) -> 1 instruction, 0 traps
    JIT->>LOG: movbe [m_logical_base + 0xCC002000], eax
    LOG-->>VEH: Access Violation (PAGE_NOACCESS MMIO page)
    VEH->>JIT: BackPatch() rewrites PC in place to call MMIO trampoline
    VEH->>MMIO: Execute Write16/32 to VI/PI/CP register
    Note over JIT,MMIO: All future executions at this PC call MMIO directly with 0 faults
```

---

## 4. Nitro Console Cumulative Architecture (PS1 + PS2 + PS3 + PSP + GC/Wii)

```mermaid
flowchart TB
    APP["Existing Nitro Console Application (C# / .NET Windows)"]
    ABI["IConsoleCore C ABI (Single Active ConsoleSession per Launch)"]

    subgraph UEF["Nitro Universal Emulation Framework (Shared C++20)"]
        MEM["Memory: VirtualMemoryArena (Flat / Masked / Dual-Sudo / Dual-BAT) + MmioBus + ReservationTable"]
        JIT["CPU/JIT: Nitro.Jit.IR + FastmemBackpatcher + PowerPcAnalyst + BlockShadow + LlvmAotCache"]
        TIM["Timing & Sync: MultiClockScheduler + HostTimebase + GpuSyncBarrier (Single/Dual-Core)"]
        GFX["Graphics: Nitro.Gfx (AbstractGfx Vulkan/D3D12) + VertexJit + Hybrid UberShaders + ShaderIR"]
        KRN["OS/State: HandleTable + VfsManager + StateSerializer + RewindRingBuffer + Nitro.Audio"]
    end

    subgraph PROFILES["Isolated Console Hardware Profiles"]
        PS1["Nitro.PS1"]
        PS2["Nitro.PS2"]
        PS3["Nitro.PS3"]
        PSP["Nitro.PSP"]
        GCW["Nitro.GCWii\nGekko/Broadway + GX/TEV + DSP + Wii IOS"]
        NEXT["Next: xemu (Xbox) | Xenia (Xbox 360) | Lichii (Switch)"]
    end

    APP --> ABI
    ABI --> PS1 & PS2 & PS3 & PSP & GCW
    ABI -.-> NEXT
    PS1 & PS2 & PS3 & PSP & GCW --> UEF
```
