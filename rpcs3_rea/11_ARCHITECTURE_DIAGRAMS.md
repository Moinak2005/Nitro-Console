# 11 — Architecture Diagrams (RPCS3 & Nitro Console PS3 Profile)

## 1. PlayStation 3 Cell + RSX Hardware & RPCS3 Emulation Topology

```mermaid
flowchart TB
    subgraph Host["Host OS Native Multithreaded Execution (79.8 MHz HostTimebase)"]
        PPU["PPU Host Threads (PowerPC64 + VMX)\nLLVM AOT Cache / Interpreter"]
        SPU["6x SPU Host Threads (128x128-bit SIMD)\n256 KB Local Store + LLVM/ASMJIT"]
        RSX["RSX Host Thread (NV47 FIFO Parser)\nCommand Flattener + ZCULL"]
        AUD["cellAudio Host Thread (5.33 ms / 256-sample)\nAudioBackend (Cubeb/XAudio2)"]
    end

    subgraph Kernel["HLE CellOS Lv2 Kernel & Modules"]
        LV2["Lv2 Syscall Table (1024 slots)\nIdManager (HandleTable) + g_fxo"]
        MOD["Cell Modules (HLE + User LLE .sprx)\ncellGcmSys / cellAudio / cellFs / cellSpurs"]
        VFS["VFS (/dev_hdd0, /dev_bdvd, /dev_flash)"]
    end

    subgraph Mem["4 GB Multi-View Virtual Memory Arena"]
        GUEST["Guest View (g_base_addr)\nWrite-Watch / Page Protection Traps"]
        SUDO["Host Sudo View (g_sudo_addr)\nUnprotected RW for RSX / MFC / HLE"]
        RES["128-Byte ReservationTable (g_reservations)\nAtomic LL/SC Version Counters"]
    end

    PPU -->|"sc syscall"| LV2
    PPU -->|"NID imports"| MOD
    MOD --> LV2
    LV2 --> VFS
    PPU <-->|"be_t load/store"| GUEST
    PPU <-->|"lwarx / stwcx."| RES
    SPU <-->|"MFC GET/PUT DMA"| SUDO
    SPU <-->|"GETLLAR / PUTLLC"| RES
    PPU <-->|"Mailboxes / Signals"| SPU
    PPU -->|"FIFO PUT/GET"| RSX
    RSX <-->|"NV47 Methods & Surfaces"| SUDO
    SPU -->|"PCM Ring Buffer"| AUD
```

---

## 2. RSX Graphics Pipeline & Async Shader Translation Flow

```mermaid
flowchart LR
    FIFO["NV47 Push-Buffer FIFO\n(RSXFIFO.h)"] --> FLAT["FIFO Flattener\n(Coalesce State/Draws)"]
    FLAT --> CACHE{"ProgramStateCache\nHash Hit?"}
    CACHE -->|"Hit"| DRAW["Record Vulkan / D3D12\nDraw Commands"]
    CACHE -->|"Miss (Async Mode)"| UBER["ShaderInterpreter\n(Uber-Shader Fallback)"]
    CACHE -->|"Miss (Worker Pool)"| DEC["VP & FP Decompilers\n(128-bit NV47 Microcode)"]
    DEC --> IR["ShaderIR / GLSL"]
    IR --> SPIRV["glslang -> SPIR-V / DXIL\nCompile PSO"]
    SPIRV -->|"Store"| CACHE
    UBER --> DRAW
    DRAW --> ASYNC["VKAsyncScheduler /\nRSXDisplayEngine Flip"]
    ASYNC --> SWAP["Host Swapchain Present\n+ Lv2 VBlank Callback"]
```

---

## 3. Multi-View Memory & 128-Byte Atomic Reservation Flow

```mermaid
sequenceDiagram
    participant PPU as PPU Thread (Guest View)
    participant RES as ReservationTable (128B Line)
    participant SPU as SPU Thread (MFC)
    participant RSX as RSX Thread (Sudo View)

    SPU->>RES: MFC_GETLLAR (Line L): Snapshot version V1 + 128B data
    PPU->>RES: stwcx. (Line L): Atomic CAS succeeds -> Version V1 -> V2
    RES-->>SPU: Invalidate reservation & raise SPU_EVENT_LR
    SPU->>RES: MFC_PUTLLC (Line L): Version mismatch (V1 != V2) -> Fail & Retry
    PPU->>RSX: Write to GPU-cached page (Guest View PAGE_READONLY trap)
    Note over PPU,RSX: VEH Trap notifies RSX to flush/invalidate cached surface
    RSX->>RSX: Read surface via Sudo View (Zero page-fault overhead)
```

---

## 4. Nitro Console Universal Emulation Architecture (Cumulative: PS1 + PS2 + PS3)

```mermaid
flowchart TB
    APP["Existing Nitro Console Application (C# / .NET Windows)\nUI | Game Library | Console Selector | Settings"]
    ABI["IConsoleCore C ABI (Dynamic On-Demand Profile Loader)"]

    subgraph UEF["Universal Emulation Framework (Shared Native C++20)"]
        MEM["Memory: MultiViewArena + VEH Fastmem + SoftwareTlb + ReservationTable"]
        JIT["CPU/JIT: FastJit (Xbyak/AsmJit) + LlvmAotCache + MultiIsa SIMD"]
        TIM["Timing: MultiClockScheduler (Cycle) + HostTimebase (Wall-Clock)"]
        GFX["Graphics: Nitro.Gfx (Vulkan/D3D12) + ShaderIR + Async PSO + TextureCache"]
        KRN["Kernel/OS: HandleTable + VfsManager + SessionRegistry + be_t/le_t"]
        IO["Audio (WASAPI/XAudio2 + Resampler) | Input | Save-State | Media"]
    end

    subgraph PROFILES["Isolated Console Hardware Profiles (Only 1 Initialized per Session)"]
        PS1["Nitro.PS1\nR3000A + GTE + GPU + SPU"]
        PS2["Nitro.PS2\nEE + VU0/1 + IOP + GS + SPU2"]
        PS3["Nitro.PS3\nCell PPU/6xSPU + MFC + RSX + Lv2"]
        FUT["Upcoming Profiles\nPSP | GC/Wii | Xbox | X360 | Switch"]
    end

    APP --> ABI
    ABI --> PS1
    ABI --> PS2
    ABI --> PS3
    ABI -.-> FUT
    PS1 --> UEF
    PS2 --> UEF
    PS3 --> UEF
```
