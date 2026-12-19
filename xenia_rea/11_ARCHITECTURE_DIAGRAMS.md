# 11 — Architecture Diagrams (Xenia & Nitro Console Xbox 360 Profile)

## 1. Xbox 360 Hardware & Xenia Execution Topology

```mermaid
flowchart TB
    subgraph Host["Host OS Native Multithreaded Execution (50 MHz xe::Clock)"]
        CPU["6x Xenon SMT Guest Threads (PowerPC64 + VMX128)\nCustom HIR 13-Pass Compiler -> x64 CodeCache"]
        GPU["Xenos CommandProcessor Thread\nPM4 Type0-3 Packets + Direct DXBC/SPIR-V"]
        APU["XMA Audio Thread (256 Contexts)\nXmaDecoder -> XAudio2 / SDL (48 kHz)"]
    end

    subgraph Kernel["Zero-BIOS HLE NT Kernel (src/xenia/kernel/)"]
        KRN["xboxkrnl.exe & xam.xex Ordinal Exports\nXThread | XEvent | XMutant | XFile | XTimer"]
        VFS["VFS (game:\\ .xex / .iso / STFS, hdd:\\, content:\\)"]
    end

    subgraph Mem["Multi-Heap 4 GB Virtual + 512 MB Physical Arena"]
        VIRT["virtual_membase_ (4 GB Aliased Heaps)\n0x00..0x80 Virtual | vA0/vC0/vE0 Physical Mirrors"]
        PHYS["physical_membase_ (512 MB Contiguous)\nShared by CPU, Xenos SharedMemory & XMA"]
        MMIO["VEH MMIOHandler + 4 KB Write-Watch"]
    end

    CPU -->|"Ordinal Calls"| KRN
    KRN --> VFS
    CPU <-->|"movbe / LOCK CMPXCHG"| VIRT
    CPU -->|"PM4 WPTR / XMA Doorbell"| MMIO
    MMIO --> GPU & APU
    GPU <-->|"512 MB ByteAddressBuffer + 10 MB EDRAM ROV"| PHYS
    APU <-->|"XMA Stream Buffers"| PHYS
```

---

## 2. Custom HIR 13-Pass JIT Compiler Pipeline (`src/xenia/cpu/`)

```mermaid
flowchart LR
    XEX["XEX2 Code Section\n(ppc_scanner.cc)"] --> FRONT["PPCFrontend\nDecode PowerPC64 + VMX128"]
    FRONT --> HIR["HIRBuilder\nSSA-Style High-Level IR"]
    HIR --> P1["ContextPromotionPass &\nConstantPropagationPass"]
    P1 --> P2["MemorySequenceCombinationPass &\nValueReductionPass"]
    P2 --> P3["DeadCodeEliminationPass &\nRegisterAllocationPass"]
    P3 --> X64["x64 Backend (Xbyak)\nEmit x86-64 + AVX2/FMA3"]
    X64 --> CACHE["CodeCache + EntryTable\n(Direct Native Execution)"]
```

---

## 3. ATI Xenos PM4 → Direct Binary DXBC/SPIR-V → 10 MB EDRAM ROV Pipeline

```mermaid
flowchart LR
    RB["PM4 Ring Buffer\n(vC0000000 Write-Combined)"] --> CP["CommandProcessor\nType0 / Type3 Packets"]
    CP --> SHMEM["SharedMemory Sync\n(Dirty 4 KB Pages -> GPU Buffer)"]
    CP --> DEC["Xenos 96-bit VLIW\nShaderTranslator"]
    DEC -->|"D3D12 Path"| DXBC["DxbcShaderTranslator\nDirect Binary DXBC + ROV OM"]
    DEC -->|"Vulkan Path"| SPIRV["SpirvShaderTranslator\nDirect Binary SPIR-V + Interlock"]
    DXBC & SPIRV --> PSO["PipelineCache\n(Zero Text Shader Parsing)"]
    PSO --> EDRAM["10 MB EDRAM RenderTargetCache\n(ROV ByteAddressBuffer / Native RT)"]
    EDRAM -->|"Resolve + XE_SWAP"| SWAP["Host D3D12 / Vulkan\nSwapchain Present"]
```

---

## 4. Nitro Console Cumulative Architecture (7 Consoles Analyzed)

```mermaid
flowchart TB
    APP["Existing Nitro Console Application (C# / .NET Windows)"]
    ABI["IConsoleCore C ABI (Single Active ConsoleSession per Launch)"]

    subgraph UEF["Nitro Universal Emulation Framework (Shared C++20)"]
        CPU["CPU: Nitro.Jit.IR + Nitro.Jit.HIR (13-Pass SSA) + PowerPcFrontend + LlvmAotCache + Hypervisor (WHPX)"]
        MEM["Memory: VirtualMemoryArena (All Modes + MultiHeap) + MmioBus + PciBus + ReservationTable"]
        TIM["Timing: MultiClockScheduler (Cycle) + HostTimebase (QPC/RDTSC) + GpuSyncBarrier"]
        GFX["Graphics: Nitro.Gfx (D3D12/Vulkan) + BinaryShaderEmitter (DXBC/SPIR-V) + ROV + GpuSharedMemory + Hybrid UberShaders"]
        IO["OS/Audio/Media: HandleTable + VfsManager + StateSerializer + Nitro.Audio + DiscIO + BlockDevice"]
    end

    subgraph PROFILES["Isolated Console Hardware Profiles"]
        PS1["Nitro.PS1"]
        PS2["Nitro.PS2"]
        PS3["Nitro.PS3"]
        PSP["Nitro.PSP"]
        GCW["Nitro.GCWii"]
        XBX["Nitro.Xbox"]
        X360["Nitro.Xbox360\nXenon VMX128 + Xenos EDRAM + XMA + HLE NT"]
        NEXT["Final Target: Lichii (Nintendo Switch)"]
    end

    APP --> ABI
    ABI --> PS1 & PS2 & PS3 & PSP & GCW & XBX & X360
    ABI -.-> NEXT
    PS1 & PS2 & PS3 & PSP & GCW & XBX & X360 --> UEF
```
