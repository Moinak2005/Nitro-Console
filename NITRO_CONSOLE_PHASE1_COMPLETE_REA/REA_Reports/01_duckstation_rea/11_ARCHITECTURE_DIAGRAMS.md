# 11 — Architecture Diagrams (Mermaid)

**Research Subject:** DuckStation / PlayStation 1 → Nitro Console Universal Architecture

---

## 1. PlayStation 1 Hardware & DuckStation Core Block Diagram

```mermaid
flowchart TB
    subgraph Clock["Master Clock (33.8688 MHz = 44100 * 768 Hz)"]
        SCHED["TimingEvents Scheduler (Intrusive Sorted List + CPU Downcount)"]
    end

    subgraph CPU_Sub["CPU Subsystem"]
        CPU["MIPS R3000A Core (Interpreter / CodeCache + JIT)"]
        COP0["COP0 (SR, CAUSE, EPC, Cache Isolation)"]
        GTE["COP2 GTE (3D Fixed-Point Math + PGXP)"]
        ICACHE["4 KB I-Cache & 1 KB Scratchpad"]
        CPU --- COP0
        CPU --- GTE
        CPU --- ICACHE
    end

    subgraph MemBus["Memory & Bus Interconnect"]
        BUS["Bus (KUSEG/KSEG0/KSEG1 + 4GB Fastmem / Page LUT)"]
        RAM["Main RAM (2 MB Default / up to 16 MB)"]
        BIOS["User-Supplied BIOS ROM (512 KB)"]
        DMA["7-Channel DMA Controller (MDEC, GPU, CDROM, SPU, PIO, OTC)"]
        BUS --- RAM
        BUS --- BIOS
        BUS <--> DMA
    end

    subgraph Devices["Hardware Peripherals"]
        INTC["Interrupt Controller (11 IRQs -> COP0 IP2)"]
        TMR["Timers 0, 1, 2 (Dotclk / HBlank / Sysclk)"]
        GPU["GPU Frontend (GP0/GP1, 1MB/2MB VRAM, CRTC)"]
        SPU["SPU (24 ADPCM Voices, 512KB RAM, Reverb)"]
        CD["CD-ROM Controller (32 Cmds, XA/CD-DA, Async Reader)"]
        MDEC["MDEC (RLE + 8x8 IDCT + YUV->RGB)"]
        PAD["PAD (Controllers & Memory Cards) / SIO / PIO"]
    end

    subgraph Host["Host Decoupled Output"]
        VTH["VideoThread -> GPUBackend (GPU_HW / GPU_SW) -> GPUDevice (D3D12/Vulkan)"]
        AUD["CoreAudioStream (XAudio2 / Cubeb / SDL)"]
    end

    SCHED --> CPU
    SCHED --> GPU
    SCHED --> SPU
    SCHED --> CD
    SCHED --> TMR
    SCHED --> DMA

    CPU <--> BUS
    BUS <--> INTC
    BUS <--> TMR
    BUS <--> GPU
    BUS <--> SPU
    BUS <--> CD
    BUS <--> MDEC
    BUS <--> PAD

    DMA <--> GPU
    DMA <--> CD
    DMA <--> SPU
    DMA <--> MDEC

    GPU --> INTC
    CD --> INTC
    DMA --> INTC
    TMR --> INTC
    SPU --> INTC
    PAD --> INTC
    INTC --> COP0

    GPU --> VTH
    CD -->|XA / CD-DA FIFO| SPU
    SPU --> AUD
```

---

## 2. CPU Execution, JIT Compilation & Fastmem Backpatch Flow

```mermaid
flowchart TD
    START["CPU::CodeCache::Execute()"] --> LUT["Index 2-Level CodeLUTArray by Guest PC"]
    LUT --> HIT{"Compiled Block Valid?"}
    HIT -->|No| COMP["Recompiler::CompileBlock()"]
    COMP --> LIVENESS["Liveness, Constant Prop & Delay-Slot Analysis"]
    LIVENESS --> EMIT["Emit Native x64 Code (Near Buffer) + Register Alloc"]
    EMIT --> PROTECT["Mark RAM Page Read-Only (ram_code_bits) & Link Exits"]
    PROTECT --> EXEC["Jump to Native Block::host_code"]
    HIT -->|Yes| EXEC

    EXEC --> MEM{"Guest Load / Store"}
    MEM -->|Inline Fastmem| ACCESS["Access [fastmem_base + guest_vaddr]"]
    ACCESS -->|RAM / BIOS Mapped| NEXT["Continue Native Block"]
    ACCESS -->|Page Fault: MMIO / Scratchpad / Code Page| VEH["PageFaultHandler (Windows VEH / SIGSEGV)"]
    VEH --> TYPE{"Fault Cause?"}
    TYPE -->|Write to Code Page| SMC["InvalidateBlocksWithPageIndex() -> Unprotect Page -> Retry"]
    TYPE -->|MMIO or Scratchpad| BACKPATCH["Emit Slow-Path Thunk in Far Buffer -> Patch Call Site"]
    BACKPATCH --> THUNK["Execute Thunk (Bus Read/Write Handler)"]
    THUNK --> NEXT

    NEXT --> EXIT["Block Exit: Add pending_ticks"]
    EXIT --> DOWN{"pending_ticks >= downcount?"}
    DOWN -->|No (Linked Block)| EXEC
    DOWN -->|Yes| EVENTS["TimingEvents::RunEvents() + Check IRQs"]
    EVENTS --> START
```

---

## 3. GPU Hardware Rendering & Shader Translation Pipeline

```mermaid
flowchart LR
    GP0["CPU / DMA2 -> GP0 Command FIFO"] --> PARSE["GPU::ExecuteCommands() (Parse Primitives & State)"]
    PARSE --> PGXP{"PGXP Enabled?"}
    PGXP -->|Yes| PRECISE["Lookup Sub-Pixel (X, Y, W) via CPU::PGXP"]
    PGXP -->|No| INTV["Use Native 16-bit Integer Vertices"]
    PRECISE --> QUEUE["VideoThread Command Queue"]
    INTV --> QUEUE

    QUEUE --> BACKEND{"GPUBackend"}
    BACKEND -->|Software| SW["GPU_SW + AVX2 Rasterizer -> g_vram (1024x512x16b)"]
    BACKEND -->|Hardware| HW["GPU_HW Batcher (BatchVertex + Dirty Rect Tracker)"]

    HW --> OVERLAP{"TexPage / VRAM Overlap?"}
    OVERLAP -->|Yes| FLUSH["Flush Batch & Copy Dirty Rect to VRAM Read Texture"]
    OVERLAP -->|No| APPEND["Append Vertices to Stream Buffer"]
    FLUSH --> APPEND

    APPEND --> SHADER["GPU_HW_ShaderGen (CLUT 4/8b, Blend, Mask/ROV, Dither)"]
    SHADER --> COMPILE["shaderc -> SPIR-V / SPIRV-Cross -> HLSL/MSL + Disk Cache"]
    COMPILE --> API["GPUDevice (D3D12 / Vulkan / D3D11 / OpenGL / Metal)"]
    API --> VRAM_RT["Upscaled Host VRAM Render Target"]
    VRAM_RT --> SCANOUT["CRTC Display Scanout (15-bit / 24-bit / Interlace) -> SwapChain"]
    SW --> SCANOUT
```

---

## 4. Memory Address Translation & Bus Routing

```mermaid
flowchart TD
    VA["32-bit Guest Virtual Address"] --> SEG{"Upper 3 Bits (Segment)"}
    SEG -->|0x00000000 - 0x7FFFFFFF| KUSEG["KUSEG (Cached, User/Kernel)"]
    SEG -->|0x80000000 - 0x9FFFFFFF| KSEG0["KSEG0 (Cached, Kernel)"]
    SEG -->|0xA0000000 - 0xBFFFFFFF| KSEG1["KSEG1 (Uncached, Kernel)"]
    SEG -->|0xC0000000 - 0xFFFFFFFF| KSEG2["KSEG2 (0xFFFE0130 CacheControl Only)"]

    KUSEG --> MASK["Physical = VA & 0x1FFFFFFF"]
    KSEG0 --> MASK
    KSEG1 --> MASK

    MASK --> RANGE{"Physical Address Decode"}
    RANGE -->|0x00000000 - 0x007FFFFF| RAM["Main RAM (2 MB Mirrored; up to 16 MB)"]
    RANGE -->|0x1F000000 - 0x1F7FFFFF| EXP1["EXP1 / PIO (8 MB)"]
    RANGE -->|0x1F800000 - 0x1F8003FF| SPAD["1 KB Scratchpad (Cached Segments Only)"]
    RANGE -->|0x1F801000 - 0x1F801FFF| MMIO["Hardware MMIO (MEMCTRL, PAD, SIO, INTC, DMA, Timers, CD, GPU, MDEC, SPU)"]
    RANGE -->|0x1FC00000 - 0x1FC7FFFF| BIOS["512 KB BIOS ROM"]
```

---

## 5. Nitro Console Target Universal Emulation Architecture

```mermaid
flowchart TB
    subgraph ExistingApp["Existing Nitro Console Application (C# / .NET — Unchanged UI)"]
        UI["Existing UI & Viewport"]
        LIB["Existing Game Library"]
        SEL["Existing Console Selection"]
    end

    subgraph Interop["Managed-to-Native Bridge (C ABI / P/Invoke)"]
        API["NitroCore_CreateSession / RunFrame / PushInput / DestroySession"]
    end

    subgraph Universal["Nitro Universal Emulation Framework (C++20)"]
        REG["Console Profile Factory (Lazy Single-Profile Activation)"]
        MEM["VirtualMemoryArena & VEH Fastmem"]
        TIM["EventScheduler (64-bit Master Clock)"]
        JIT["JIT Engine (CodeCache, Block Linker, X64 Emitter)"]
        GFX["Nitro.Gfx (D3D12 / Vulkan + PSO Cache + RenderThread)"]
        AUD["Nitro.Audio (WASAPI / XAudio2 Ring Buffer)"]
        MED["Nitro.Media (CUE/ISO/CHD Async Reader)"]
        STA["Nitro.State (Save States & Runahead)"]
    end

    subgraph Profiles["Isolated Console Hardware Profiles (Only Selected Profile Initializes)"]
        PS1["Nitro.PS1 (Active Session: R3000A, GTE, GP0/1, SPU, CDROM, MDEC)"]
        PS2["Nitro.PS2 (Unloaded)"]
        PS3["Nitro.PS3 (Unloaded)"]
        OTH["PSP / GC-Wii / Xbox / Xbox 360 / Switch (Unloaded)"]
    end

    UI --> API
    LIB --> API
    SEL --> API
    API --> REG
    REG -->|Instantiates Only Selected Console| PS1
    PS1 --> MEM
    PS1 --> TIM
    PS1 --> JIT
    PS1 --> GFX
    PS1 --> AUD
    PS1 --> MED
    PS1 --> STA
```
