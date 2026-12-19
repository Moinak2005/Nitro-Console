# 11 — Architecture Diagrams (xemu & Nitro Console Original Xbox Profile)

## 1. Original Xbox Hardware & xemu Virtualization Topology

```mermaid
flowchart TB
    subgraph CPU["vCPU Thread (Intel Pentium III 733 MHz / 32-Bit x86)"]
        HV["Hardware Hypervisor (WHPX / KVM / HVF)\nor TCG Software JIT Fallback"]
    end

    subgraph UMA["64 MB / 128 MB Unified Memory (UMA) + 0xFF000000 ROMs"]
        RAM["Shared DDR SDRAM (0x00000000 - 0x03FFFFFF)\nRing-0 Xbox Kernel + Game + Push-Buffers + Surfaces"]
        ROM["User-Supplied MCPX Boot ROM (512 B)\n+ Flash BIOS ROM (256 KB - 1 MB)"]
    end

    subgraph NV2A["NV2A GPU Thread (BAR0: 0xFD000000)"]
        FIFO["PFIFO Puller (DMAObject / RAMHT)"]
        PG["PGRAPH (Kelvin 3D 0x0097)\n128-bit VSH + 8-Stage Register Combiners"]
        VK["Vulkan / OpenGL Backend\nUmaSurfaceCache + Compute Deswizzle + PCRTC"]
    end

    subgraph MCPX["MCPX Southbridge & Audio Thread"]
        VP["APU Voice Processor (256 Voices)\nXbox ADPCM + SVF + 3D HRTF"]
        DSP["Dual Motorola DSP56300 (GP & EP)\ndsp_jit.c + AC'97 ACI (48 kHz)"]
        CHIP["PCI | IDE (FATX HDD + .xiso DVD) | USB OHCI (XID)\nSMBus (SMC / Video Encoders / EEPROM) | NVNet"]
    end

    HV <-->|"Native EPT RAM Access"| RAM
    HV -->|"Reset 0xFFFFFFF0"| ROM
    HV -->|"MMIO Exit (PUT)"| FIFO
    HV <-->|"PIO / MMIO Exits"| CHIP
    HV -->|"MMIO Exit (0xFE800000)"| VP
    FIFO --> PG --> VK
    PG <-->|"UMA Dirty Surfaces"| RAM
    VP --> DSP
    VP <-->|"Voice Buffers"| RAM
    CHIP <-->|"IDE / USB / NVNet DMA"| RAM
```

---

## 2. NV2A Shader Translation & Surface Coherence Pipeline

```mermaid
flowchart LR
    PUSH["DMA Push-Buffer\n(UMA RAM)"] --> PFIFO["PFIFO Puller\n(DMAObject Map)"]
    PFIFO --> PGRAPH["PGRAPH Kelvin 3D\nMethod Dispatch"]
    PGRAPH --> VSH{"Programmable\nVSH Enabled?"}
    VSH -->|"Yes"| VPROG["vsh-prog.c\n128-bit VLIW Decompiler"]
    VSH -->|"No"| VFF["vsh-ff.c\nFixed-Function T&L"]
    PGRAPH --> PSH["psh.c\n4x Tex Shaders + 8-Stage\nRegister Combiners"]
    VPROG & VFF --> GEOM["geom.c\nQuad/Poly Expansion"]
    GEOM & PSH --> SPIRV["GLSL -> SPIR-V\nVulkan Pipeline Cache"]
    SPIRV --> DRAW["Vulkan Draw +\nCompute Surface Deswizzle"]
    DRAW --> PCRTC["PCRTC 59.94 Hz VBlank\n+ Video Encoder Field"]
```

---

## 3. Windows WHPX VM-Exit Execution Flow (`Nitro.Xbox`)

```mermaid
sequenceDiagram
    participant Guest as Xbox Ring-0 Game (x86)
    participant WHPX as Windows Hypervisor (WHPX)
    participant Bus as Nitro MmioBus / PortIoBus
    participant NV2A as NV2A PFIFO / PGRAPH Thread

    Guest->>WHPX: Normal x86 / SSE / RAM instructions
    Note over Guest,WHPX: Executes natively on host CPU silicon (0 emulation overhead)
    Guest->>WHPX: Write NV2A PUT register (0xFD003240)
    WHPX-->>Bus: VM-Exit (Unmapped EPT MMIO page)
    Bus->>NV2A: Update PFIFO PUT & signal PGRAPH worker
    Bus-->>WHPX: Resume vCPU
    NV2A->>WHPX: VBlank / GPU IRQ -> WHvRequestInterrupt()
    WHPX->>Guest: Inject 8259A PIC IRQ into Guest IDT
```

---

## 4. Nitro Console Cumulative Architecture (PS1 + PS2 + PS3 + PSP + GC/Wii + Xbox)

```mermaid
flowchart TB
    APP["Existing Nitro Console Application (C# / .NET Windows)"]
    ABI["IConsoleCore C ABI (Single Active ConsoleSession per Launch)"]

    subgraph UEF["Nitro Universal Emulation Framework (Shared C++20)"]
        CPU["CPU: Nitro.Jit.IR + FastmemBackpatcher + PowerPcAnalyst + LlvmAotCache + HypervisorBackend (WHPX)"]
        MEM["Memory & Bus: VirtualMemoryArena (All Modes) + MmioBus + PciBus/PortIoBus + ReservationTable"]
        TIM["Timing & Sync: MultiClockScheduler + HostTimebase + GpuSyncBarrier"]
        GFX["Graphics: Nitro.Gfx (Vulkan/D3D12) + VertexJit + Hybrid UberShaders + ShaderIR + UmaSurfaceCache"]
        IO["OS/Audio/Media: HandleTable + VfsManager + StateSerializer + Nitro.Audio + DiscIO + BlockDevice"]
    end

    subgraph PROFILES["Isolated Console Hardware Profiles"]
        PS1["Nitro.PS1"]
        PS2["Nitro.PS2"]
        PS3["Nitro.PS3"]
        PSP["Nitro.PSP"]
        GCW["Nitro.GCWii"]
        XBX["Nitro.Xbox\nWHPX x86 + NV2A + MCPX APU + DSP56300"]
        NEXT["Next: Xenia (Xbox 360) | Lichii (Switch)"]
    end

    APP --> ABI
    ABI --> PS1 & PS2 & PS3 & PSP & GCW & XBX
    ABI -.-> NEXT
    PS1 & PS2 & PS3 & PSP & GCW & XBX --> UEF
```
