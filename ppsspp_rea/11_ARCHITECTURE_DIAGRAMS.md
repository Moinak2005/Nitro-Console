# 11 — Architecture Diagrams (PPSSPP & Nitro Console PSP Profile)

## 1. PlayStation Portable Hardware & PPSSPP Execution Topology

```mermaid
flowchart TB
    subgraph Loop["Single Deterministic EmuThread (CoreTiming: 1-333 MHz)"]
        CPU["Allegrex MIPS32R2 + VFPU (128x float)\nIR-Based JIT (X64IRJit) / IRInterpreter"]
        HLE["Zero-BIOS HLE Kernel (Core/HLE/)\nNID Syscall Table + sceKernelThread"]
        GE["Graphics Engine (GPUCommon)\nDisplay-List Queue + 256-Reg GEState"]
        ME["Media Engine\nHLE Codecs (SasAudio/ATRAC3/AVC) or LLE MeCore"]
    end

    subgraph Mem["1 GB Masked Virtual Arena (MEMVIEW32_MASK = 0x3FFFFFFF)"]
        RAM["Main RAM (32 MB / 64 MB Slim)\n0x08000000 (+ Cached/Uncached Mirrors)"]
        VRAM["eDRAM VRAM (2 MB, 4x Mirrored)\n0x04000000 - 0x047FFFFF"]
        SP["Scratchpad SRAM (16 KB)\n0x00010000"]
        SHAD["blockShadow Array (O(1) PC -> Block ID\n+ ReplaceTables Native Hooks)"]
    end

    subgraph Host["Host Output & Storage"]
        GFX["thin3d RHI -> Vulkan / D3D11 / GL / Metal"]
        AUD["StereoResampler / GranularMixer -> Host Audio"]
        VFS["disc0: (ISO/CSO/CHD) & ms0: (Memory Stick)"]
    end

    CPU <-->|"Masked Fastmem"| RAM
    CPU <-->|"Masked Fastmem"| SP
    CPU -->|"O(1) Block Lookup"| SHAD
    CPU -->|"NID syscall"| HLE
    HLE -->|"sceGeListEnQueue"| GE
    HLE -->|"sceIo / sceUmd"| VFS
    HLE -->|"sceSas / sceAudio"| ME
    GE <-->|"Read Vertices/Textures"| RAM
    GE <-->|"VirtualFramebuffer"| VRAM
    GE --> GFX
    ME --> AUD
```

---

## 2. Two-Stage IR-Based Dynamic Recompiler Flow (`Core/MIPS/IR/` → `X64IRJit`)

```mermaid
flowchart LR
    PC["Guest PC"] --> SHAD{"blockShadow[PC]\nHit?"}
    SHAD -->|"Hit (JIT Block)"| EXEC["Execute Native x64 Block\n(Subtract downcount)"]
    SHAD -->|"Hit (Hook)"| REPL["ReplaceTables\nNative C++/SIMD Func"]
    SHAD -->|"Miss (0)"| FRONT["IRFrontend\nDecode MIPS32R2 + VFPU"]
    FRONT --> FOLD["Eliminate Delay Slots &\nFold vpfxs/vpfxt/vpfxd Prefixes"]
    FOLD --> OPT["IRPassSimplify\nConst Prop / Dead Store / Fold"]
    OPT -->|"JIT Enabled"| X64["X64IRJit + X64IRRegCache\nEmit x86-64 + SSE/AVX2"]
    OPT -->|"No-JIT Platform"| INT["IRInterpreter\nThreaded OI* Loop"]
    X64 -->|"Store Handle"| SHAD
    X64 --> EXEC
```

---

## 3. PSP Graphics Engine (GE) → JIT Vertex Decoder → `thin3d` Pipeline

```mermaid
flowchart LR
    DL["GE Display List\n(FastRunLoop)"] --> STATE["GEState::cmdmem[256]\nDirty Flags"]
    STATE -->|"GE_CMD_PRIM /\nBEZIER / SPLINE"| VDEC["VertexDecoderX86 (JIT)\nUnpack Packed PSP Vertices"]
    STATE --> SID["Hash VShaderID /\nFShaderID Bitfields"]
    SID -->|"Cache Miss"| GEN["VertexShaderGenerator &\nFragmentShaderGenerator"]
    GEN --> TRANS["ShaderTranslation\nglslang -> SPIR-V / HLSL"]
    TRANS --> PSO["thin3d Pipeline Cache"]
    VDEC --> DRAW["DrawEngineCommon\nStream VB + Bind Textures/CLUT"]
    PSO --> DRAW
    DRAW --> FB["VirtualFramebuffer\n(2 MB VRAM Tracking)"]
    FB --> PRES["PresentationCommon\n59.94 Hz VBlank Flip"]
```

---

## 4. Nitro Console Cumulative Architecture (PS1 + PS2 + PS3 + PSP)

```mermaid
flowchart TB
    APP["Existing Nitro Console Application (C# / .NET Windows)"]
    ABI["IConsoleCore C ABI (Single Active Profile per Session)"]

    subgraph UEF["Nitro Universal Emulation Framework (Shared C++20)"]
        MEM["Memory: VirtualMemoryArena (4GB / Masked / Dual-View) + VEH + TLB + ReservationTable"]
        JIT["CPU/JIT: Nitro.Jit.IR + BlockShadow + LlvmAotCache + MultiIsa SIMD"]
        TIM["Timing: MultiClockScheduler (Fractional Cycles) + HostTimebase (Wall-Clock)"]
        GFX["Graphics: Nitro.Gfx (Vulkan/D3D12) + VertexJit + ShaderWriter + ShaderIR + Async PSO"]
        KRN["OS/State: HandleTable + VfsManager + SessionRegistry + StateSerializer + RewindRingBuffer"]
    end

    subgraph PROFILES["Isolated Console Hardware Profiles"]
        PS1["Nitro.PS1"]
        PS2["Nitro.PS2"]
        PS3["Nitro.PS3"]
        PSP["Nitro.PSP\nAllegrex + VFPU + GE + HLE Kernel"]
        NEXT["Next: Dolphin (GC/Wii) | xemu | Xenia | Lichii"]
    end

    APP --> ABI
    ABI --> PS1 & PS2 & PS3 & PSP
    ABI -.-> NEXT
    PS1 & PS2 & PS3 & PSP --> UEF
```
