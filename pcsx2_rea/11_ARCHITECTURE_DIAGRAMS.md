# 11 — Architecture Diagrams (PCSX2 / PlayStation 2)

**Research Subject:** PCSX2 / PlayStation 2 → Nitro Console Universal Architecture

---

## 1. PlayStation 2 Dual-CPU & Streaming Co-Processor Block Diagram

```mermaid
flowchart TB
    subgraph EE_Domain["Emotion Engine Domain (294.912 MHz / Bus 147.456 MHz)"]
        EE["R5900 CPU (MIPS-III/IV + 128b MMI + Non-IEEE FPU + 48-Entry TLB)"]
        SPR["16 KB Scratchpad"]
        RAM["32 MB EE RDRAM (up to 128 MB)"]
        DMAC["10-Channel EE DMAC (Chain / MFIFO / Stall)"]
        VU0["VU0 (4KB Micro/Data, COP2 Macro + Micro)"]
        VIF0["VIF0"]
        VIF1["VIF1 (Unpack + DIRECT + MFIFO)"]
        VU1["VU1 (16KB Micro/Data, EFU, XGKICK)"]
        IPU["IPU (MPEG-1/2 Decoder)"]
        GIF["GIF Arbiter (Path 1 / Path 2 / Path 3)"]
        EE_INTC["EE INTC (15 IRQs) & 4 EE Timers"]
    end

    subgraph GS_Domain["Graphics Synthesizer Domain (147.456 MHz)"]
        GS["GS Rasterizer (Contexts 0 & 1, DATE, AFAIL, CRTC)"]
        EDRAM["4 MB Swizzled eDRAM (Pages / Blocks / Columns)"]
        GS --- EDRAM
    end

    subgraph Bridge["Inter-Processor Bridge"]
        SIF["SIF / SBUS (SIF0 / SIF1 / SIF2 128-word FIFOs)"]
    end

    subgraph IOP_Domain["I/O Processor Domain (36.864 MHz — Exact 1:8 EE Ratio)"]
        IOP["IOP R3000A CPU + 2 MB IOP RAM"]
        IOPDMA["13-Channel IOP DMAC & 6 IOP Timers"]
        SPU2["SPU2 (Dual 24-Voice Cores @ 48 kHz + 2 MB RAM)"]
        CDVD["CDVD Optical Drive & Mechacon"]
        PERIPH["SIO2 (DualShock 2 / 8 MB MemCard), OHCI USB, DEV9 (HDD/Net), FW"]
    end

    EE <--> RAM
    EE <--> SPR
    EE <--> VU0
    EE <--> DMAC
    EE <--> EE_INTC

    DMAC --> VIF0 --> VU0
    DMAC --> VIF1 --> VU1
    VIF1 -->|Path 2 DIRECT| GIF
    VU1 -->|Path 1 XGKICK| GIF
    DMAC -->|Path 3 GIF DMA| GIF
    DMAC <--> IPU
    GIF --> GS

    DMAC <--> SIF
    SIF <--> IOPDMA
    IOP <--> IOPDMA
    IOPDMA <--> SPU2
    IOPDMA <--> CDVD
    IOPDMA <--> PERIPH
```

---

## 2. PCSX2 Three-Thread Pipeline (EE/IOP + MTVU + MTGS)

```mermaid
flowchart LR
    subgraph T1["Thread 1: EE / IOP Core Thread"]
        R5900["R5900 JIT + vTLB Fastmem"]
        IOP_T["IOP R3000A JIT (Time-Sliced 1:8)"]
        DMAC_T["EE/IOP DMAC + VIF0 + GIF Arbiter + SPU2 + IPU"]
        R5900 <--> DMAC_T
        R5900 <--> IOP_T
    end

    subgraph Q1["16 MB Lock-Free SPSC Ring Buffer"]
        RB_VU["VU_Thread Ring Buffer (Unpack + ExecuteVU)"]
    end

    subgraph T2["Thread 2: MTVU Thread"]
        VU1_JIT["microVU JIT (VU1 + VIF1 Unpack)"]
    end

    subgraph Q2["8 MB Lock-Free SPSC Ring Buffer"]
        RB_GS["MTGS Ring Buffer (Paths 1/2/3 + VSync)"]
    end

    subgraph T3["Thread 3: MTGS Render Thread"]
        GS_STATE["GSState + GSRendererHW / GSRendererSW"]
        GS_DEV["GSDevice (D3D12 / Vulkan / GL / Metal) -> SwapChain"]
        GS_STATE --> GS_DEV
    end

    DMAC_T -->|VIF1 Packets| RB_VU --> VU1_JIT
    VU1_JIT -->|Path 1 XGKICK| RB_GS
    DMAC_T -->|Paths 2 & 3 + VSync| RB_GS
    RB_GS --> GS_STATE
    GS_STATE -.->|Rare Sync: WaitGS / VRAM Readback| DMAC_T
    VU1_JIT -.->|Rare Sync: WaitVU / Stall| DMAC_T
```

---

## 3. vTLB & VEH Fastmem Memory Translation Flow

```mermaid
flowchart TD
    VA["32-bit EE Virtual Address"] --> FAST{"Fastmem Enabled?"}
    FAST -->|Yes| DIRECT["Direct Access: [fastmem_base + VA]"]
    DIRECT -->|Mapped RDRAM / ROM| OK["Return Data (Zero Overhead)"]
    DIRECT -->|Page Fault: MMIO / Unmapped / Code Page| VEH["OS Page Fault Handler"]
    VEH --> BP["vtlb_BackpatchLoadStore() -> Patch to Slow-Path Dispatcher"]

    FAST -->|No / Slow Path| VMAP["Lookup VTLBVirtual = vmap[VA >> 12]"]
    BP --> VMAP
    VMAP --> ADD["addr = entry.value + VA"]
    ADD --> SIGN{"Sign Bit (MSB) Set?"}
    SIGN -->|No (RAM Pointer)| RAM_ACC["Direct Host Memory Read/Write at addr"]
    SIGN -->|Yes (MMIO Handler)| HANDLER["Extract Handler ID (low 7 bits) & PAddr -> Call 8/16/32/64/128-bit Handler"]
```

---

## 4. Nitro Console Dual-Profile Architecture (PS1 + PS2 on One Framework)

```mermaid
flowchart TB
    HOST["Existing Nitro Console App (C# / .NET — Unchanged UI)"] --> ABI["NitroCore.dll (C ABI)"]
    ABI --> FACTORY["Console Profile Factory (Instantiates ONLY Selected Console)"]

    subgraph FW["Nitro Universal Emulation Framework (C++20)"]
        VMA["VirtualMemoryArena + SoftwareTlb + VEH"]
        TIM["MultiClockScheduler (Single & Coupled Clocks)"]
        JIT["JitEngine (Xbyak x64 + 128b XMM/YMM + Program Cache)"]
        RING["SpscRingBuffer (Decoupled Worker Queues)"]
        GFX["Nitro.Gfx (D3D12 / Vulkan + TextureCache + PSO Cache)"]
        AUD["Nitro.Audio (WASAPI / XAudio2) & Nitro.Media (ISO/CHD/CSO)"]
    end

    FACTORY -->|Session: PS1| PS1["Nitro.PS1 (R3000A, GTE, GP0/1, SPU, CDROM)"]
    FACTORY -->|Session: PS2| PS2["Nitro.PS2 (R5900, VU0/1, VIF/GIF/GS, IOP, SPU2, IPU, CDVD)"]

    PS1 --> FW
    PS2 --> FW
```
