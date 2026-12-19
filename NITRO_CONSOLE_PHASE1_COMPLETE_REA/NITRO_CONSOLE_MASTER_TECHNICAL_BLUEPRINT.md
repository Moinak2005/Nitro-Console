# NITRO CONSOLE — MASTER UNIVERSAL EMULATION TECHNICAL BLUEPRINT

**Synthesized From:** 8 Independent Repository Reverse Engineering Analyses (104 REA Documents)
**Host Application:** Existing Nitro Console Windows Application (C# / .NET — UI, Game Library, and Console Selector Preserved Unchanged)
**Target Core Architecture:** One Unified Native C++20 Universal Emulation Framework (`NitroCore`) + 8 Isolated On-Demand Console Hardware Profiles

## 1. Executive Architecture & Design Mandate

Nitro Console's existing Windows application remains the sole host shell. Rather than launching external emulator executables or forcing incompatible console hardware into a rigid one-size-fits-all loop, Nitro Console loads **one native C++20 console profile DLL on demand** via a stable C ABI (`IConsoleCore`) when a user launches a title, binds it to the shared `NitroCore` Universal Emulation Framework, and destroys the entire session cleanly on exit.

### Core Architectural Invariants

1. **Single Active Profile per Session:** Launching a PS1 title initializes **only** `Nitro.PS1`; PS2, PS3, PSP, GC/Wii, Xbox, Xbox 360, and Switch profiles remain unloaded on disk.

2. **Zero-Singleton Dependency Injection:** Every subsystem receives a scoped `ConsoleSession&` root (extracted from Dolphin's `Core::System&` pattern), guaranteeing zero global state leakage across console switches.

3. **Strict Clean-Room Legal Compliance:** 7 of the 8 research subjects are copyleft (`GPL-2.0`, `GPL-2.0+`, `GPL-3.0+`) or non-commercial/strict (`CC-BY-NC-ND-4.0`, `PolyForm-Strict-1.0.0`); only Xenia is permissive (`BSD-3-Clause`). Nitro Console extracts **architectural principles only**, implements all cores independently, and never bundles proprietary BIOS ROMs, firmware, or encryption keys.

### Extraction Source Map

| Research Subject | Verified Commit | Extracted Blueprint Pillar | 
| ----- | ----- | ----- | 
| **Lichii** (`GPL-3.0+`) | `2dada099` | Application architecture, project structure, 3-tier configuration, game/content management & UI integration bridge (+ Switch hardware profile) | 
| **DuckStation** (`CC-BY-NC-ND-4.0` / `PolyForm`) | `db9e9802` | PS1 R3000A CPU + GTE, 2D/3D GPU, 2 MB memory/fastmem, SPU audio, and cycle-accurate event timing | 
| **PCSX2** (`GPL-3.0+`) | `65c48e47` | PS2 Emotion Engine (R5900), VU0/VU1 vector units, Graphics Synthesizer (GS), and EE/IOP memory + MTGS/MTVU | 
| **RPCS3** (`GPL-2.0`) | `ffbb3493` | PS3 Cell PPU, 6× SPUs + MFC, RSX (NV47) GPU, dual Guest+Sudo memory, and 128-byte atomic/multicore synchronization | 
| **PPSSPP** (`GPL-2.0+`) | `50d1ddce` | PSP Allegrex MIPS32R2 + VFPU, portable linear IR JIT, GE GPU + VertexJit, and zero-BIOS HLE hardware | 
| **Dolphin** (`GPL-2.0+`) | `2a1bcd93` | GameCube/Wii Gekko/Broadway CPU, GX/TEV GPU + Hybrid UberShaders, BAT dual-view memory, DSP & Wii IOS peripherals | 
| **xemu** (`GPL-2.0`) | `fdffc507` | Original Xbox WHPX x86 virtualization, NV2A GPU, 64 MB UMA, and MCPX APU / DSP56300 / PC chipset hardware | 
| **Xenia** (`BSD-3-Clause`) | `95a5c3ee` | Xbox 360 Xenon PowerPC64/VMX128 + 13-pass HIR JIT, Xenos GPU + direct binary DXBC/SPIR-V + 10 MB EDRAM ROV, and XMA/HLE NT hardware | 

## 2. Application Architecture, Project Structure, Configuration, Game Management & UI Integration (Extracted from Lichii)

Lichii (`src/frontend_common/`, `src/core/frontend/`, `src/common/settings*`, `src/lichii/`) demonstrates the cleanest separation between **emulator core**, **headless application services**, and **host UI toolkit** across all 8 repositories. Nitro Console adopts these exact architectural boundaries to connect its **existing C#/.NET Windows UI** to native C++20 emulation cores without redesigning the UI.

### 2.1 Four-Layer Application & UI Integration Boundary

| Layer | Lichii Reference Pattern | Nitro Console Implementation | 
| ----- | ----- | ----- | 
| **1. Host UI Shell** | `src/lichii/` (`main_window`, `game/game_grid`, `bootmanager.h`) | **Existing Nitro Console C#/.NET Application** (unchanged UI, library, console selector, settings screens) | 
| **2. Core–UI Surface Bridge** | `src/core/frontend/emu_window.h` (`EmuWindow`, `WindowSystemInfo`, `FramebufferLayout`) + `GRenderWindow` + `EmuThread` | **`IConsoleCore` C ABI** passing the existing Nitro viewport's native Windows `HWND` + `(width, height, dpi)` to `NitroCore`, while all emulation runs on a dedicated native `EmuThread`—never blocking the C# UI dispatcher | 
| **3. Headless Application Services** | `src/frontend_common/` (`config.h`, `content_manager.h`, `data_manager.h`, `firmware_manager.h`, `mod_manager.h`, `play_time_manager.h`, `recommended_settings.h`) | Shared C#/.NET + C++ service layer managing per-console user-supplied firmware paths, game metadata/save directories, mods/texture packs, play time, and GPU-vendor-aware default profiles | 
| **4. Native Emulation Core** | `src/core/` + `src/video_core/` + `src/audio_core/` + `src/hid_core/` | `NitroCore.dll` (Universal Framework) + dynamically loaded `NitroCore.<Console>.dll` | 

### 2.2 Three-Tier Hierarchical Configuration Engine

Extracted from Lichii's `src/common/settings_setting.h` (`SwitchableSetting<Type, ranged>`) and `src/frontend_common/config.h` (`Config::ConfigType`):

* **Tier 1 — Global Defaults (`GlobalConfig`):** System-wide graphics backend (Vulkan/D3D12), audio device, shader cache toggle, and host-detected defaults (`Core::GameSettings::GPUVendor` — NVIDIA/AMD/Intel workarounds).

* **Tier 2 — Per-Console & Per-Game Overrides (`PerGameConfig`):** Every setting implements `UsingGlobal()` / `SetGlobal(bool)` and a `runtime_modifiable` flag (e.g., resolution scale or VSync can change live; RAM size or CPU backend requires restart). On session exit, registered `restore_functions` automatically revert all per-game overrides back to global values.

* **Tier 3 — Input Profiles (`InputProfile`):** Named controller mappings decoupled from game configs so users share one DualSense/Xbox profile across titles.

### 2.3 Game & Content Management Architecture

Extracted from Lichii's `src/frontend_common/` (`content_manager.h`, `firmware_manager.h`, `mod_manager.h`, `data_manager.h`):

* **Unified Content Indexing:** Each console profile exposes a lightweight metadata probe (`ProbeTitleMetadata(path)`) returning Title ID, Display Name, Region, and Console Type without initializing the full hardware core.

* **Per-Console User-Supplied Firmware Manager (`FirmwareManager`):** Tracks user-supplied BIOS/firmware paths per console (`PS1 BIOS`, `PS2 BIOS`, `PS3UPDAT.PUP`, `Xbox MCPX+BIOS`, `Switch Keys/Firmware`) and marks zero-BIOS profiles (`PSP`, `GC/Wii`, `Xbox 360`) as ready out of the box.

* **Isolated Data Layout:** Separate per-console subdirectories under `%AppData%\NitroConsole\` for `saves/`, `savestates/`, `shaders/`, `aot_cache/`, and `mods/` (texture replacements, patches).

### 2.4 Unified Nitro Console Repository & Build Structure

```
NitroConsole/
├── App/                              # Existing C# / .NET Windows Application (UI, Library, Selector)
│   ├── Services/                     # Headless Config (3-Tier), FirmwareManager, ContentManager, ModManager
│   └── Interop/                      # IConsoleCore.cs (P/Invoke C ABI + HWND Surface Host)
├── NitroCore/                        # Shared Universal Emulation Framework (Native C++20)
│   ├── Core/                         # IConsoleCore ABI, ConsoleSession, ConfigRegistry, Logging
│   ├── Memory/                       # VirtualMemoryArena (All Modes), MmioBus, PciBus, ReservationTable
│   ├── Jit/                          # Nitro.Jit.IR, Nitro.Jit.HIR (13-Pass SSA), PowerPcFrontend, AArch64Frontend, LlvmAotCache, WhpxBackend
│   ├── Gfx/                          # AbstractGfx (Vulkan/D3D12), ShaderRecompiler (Direct SPIR-V/DXBC), Hybrid UberShaders, VertexJit, GpuSharedMemory, ROV
│   ├── Timing/                       # MultiClockScheduler (Cycle) & HostTimebase (Wall-Clock)
│   ├── Kernel/                       # HandleTable, VfsManager, AddressArbiter, IpcDispatcher, Endian (be_t/le_t)
│   └── Io/                           # Nitro.Audio (WASAPI/XAudio2/Cubeb), Nitro.Input, StateSerializer/Rewind, DiscIO/BlockDevice
└── Profiles/                         # Isolated Console Hardware DLLs (Only 1 Loaded per Session)
    ├── Nitro.PS1/                    # DuckStation-derived architecture
    ├── Nitro.PS2/                    # PCSX2-derived architecture
    ├── Nitro.PS3/                    # RPCS3-derived architecture
    ├── Nitro.PSP/                    # PPSSPP-derived architecture
    ├── Nitro.GCWii/                  # Dolphin-derived architecture
    ├── Nitro.Xbox/                   # xemu-derived architecture
    ├── Nitro.Xbox360/                # Xenia-derived architecture
    └── Nitro.Switch/                 # Lichii-derived architecture

```

## 3. Universal Emulation Framework (`NitroCore`) Specification

Every shared component below is justified by 2+ researched consoles:

| Subsystem | Shared Capabilities | Consoles Served | 
| ----- | ----- | ----- | 
| **`Nitro.Memory`** | `VirtualMemoryArena` supporting **7 modes**: Flat 4 GB (PS1/PS2), Masked 1 GB (PSP), Dual Guest+Sudo (PS3), Dual Physical+BAT (GC/Wii), Multi-Heap Virtual+Physical (Xbox 360), 39-Bit Sparse 512 GB (Switch), WHPX GPA (Xbox) + **VEH `FastmemBackpatcher`** + **`ReservationTable`** (128B LL/SC) + **`MmioBus`** / **`PciBus`** | All 8 | 
| **`Nitro.Jit` & `Nitro.Cpu`** | **3-Tier JIT + Hypervisor**: (1) `Nitro.Jit.IR` + `BlockShadow` O(1) lookup (PS1/PS2/PSP), (2) `Nitro.Jit.HIR` 13-pass SSA + shared `PowerPcFrontend` (GC/Wii, PS3, Xbox 360) + `AArch64Frontend` (Switch) + `AotPrecompiler`, (3) `Nitro.Jit.Llvm` AOT disk cache (PS3), (4) **Windows `WHPX`** native virtualization (Original Xbox) | All 8 | 
| **`Nitro.Gfx`** | `AbstractGfx` (Vulkan + D3D12) + **`ShaderRecompiler`** (SSA IR + vendor workaround passes + **Direct Binary SPIR-V/DXBC** emission) + **`ShaderWriter`** (fixed-function bitfield IDs) + **Hybrid UberShaders & `AsyncShaderCompiler`** + **`VertexJit`** + **`GpuSharedMemory` + ROV** + `TextureCache`/CLUT + Compute Deswizzling | All 8 | 
| **`Nitro.Timing`** | **Dual-Pillar Engine**: (1) **`MultiClockScheduler`** (fractional `usToCycles`, integer `TIMER_RATIO`, `cyclesLate`, `GpuSyncBarrier` Single/Dual-Core) for deterministic cycle consoles; (2) **`HostTimebase`** (QPC / raw `RDTSC`, futex `AddressArbiter`) for multicore/hypervisor consoles | All 8 | 
| **`Nitro.Kernel` & `Nitro.Io`** | `HandleTable`, `VfsManager`, `IpcDispatcher`, `be_t`/`le_t`, bidirectional `StateSerializer` + `RewindRingBuffer`, `Nitro.Audio` (WASAPI/XAudio2/Cubeb + Resampler), `Nitro.Input` (XInput/SDL/HID), `DiscIO` (`CUE`/`BIN`/`ISO`/`CSO`/`CHD`/`RVZ`) + `BlockDevice` (Virtual HDD) | All 8 | 

## 4. Console Hardware Profile Blueprints (Extracted from Each REA)

### 4.1 PlayStation 1 — `Nitro.PS1` (Extracted from DuckStation)

* **CPU (`R3000A` + `GTE`):** 32-bit little-endian MIPS I @ 33.8688 MHz with 32 GPRs, COP0 exceptions, and the **Geometry Transformation Engine (GTE / COP2)** fixed-point 3D matrix/lighting/perspective unit. Uses `Nitro.Jit.IR` with `BlockShadow` + `FastmemBackpatcher` and cycle-accurate GTE stall accounting.

* **GPU:** 1 MB VRAM (`1024×512` 16-bit) fixed-function 2D/3D rasterizer (`GP0` draw commands, `GP1` display/FIFO control), affine (non-perspective-correct) texturing, 15-bit color dithering, and semi-transparency modes. Rendered via `Nitro.Gfx` (D3D12/Vulkan) with PGXP sub-pixel precision and optional software-renderer parity.

* **Memory:** 2 MB Main RAM + 1 KB Scratchpad + 512 KB user-supplied BIOS ROM (`0x1FC00000`) + MMIO (`0x1F801000`), mapped into a flat 4 GB `VirtualMemoryArena` with KUSEG/KSEG0/KSEG1 mirroring and 7-channel DMA controller (`MDEC`, `GPU`, `CDROM`, `SPU`, `PIO`, `OTC`).

* **Audio (`SPU`):** 24-voice hardware ADPCM synthesizer @ 44.1 kHz with per-voice ADSR envelopes, pitch modulation, noise, CD-DA/XA-ADPCM mixing, and 512 KB Sound RAM reverb.

* **Timing:** Single-clock deterministic `MultiClockScheduler` (33.8688 MHz master clock, 3× hardware timers, HBlank/VBlank, CD-ROM sector/seek timing, and exact DMA cycle stealing).

### 4.2 PlayStation 2 — `Nitro.PS2` (Extracted from PCSX2)

* **Emotion Engine (`EE` — R5900):** 128-bit MIPS III/IV superscalar CPU @ 294.912 MHz with 32× 128-bit MMI SIMD GPRs, non-IEEE-754 single-precision FPU (clamped floats, no NaN/Inf), and 10-channel DMAC + VIF0/VIF1 + GIF + IPU. Emulated via `Nitro.Jit.IR` with 128-bit XMM/YMM register allocation and `MultiIsa` SIMD.

* **Vector Units (`VU0` & `VU1`):** Dual 294.912 MHz VLIW floating-point co-processors (Upper + Lower 32-bit instructions per cycle, 32× 128-bit VF regs, 16× VI regs; `VU0` operates in COP2 Macro or Micro mode; `VU1` feeds the GS directly via `XGKICK`). Accelerated by dedicated microVU JIT + **MTVU** lock-free `SpscRingBuffer` worker thread.

* **Graphics Synthesizer (`GS`):** 147.456 MHz rasterizer with **4 MB on-die eDRAM** supporting arbitrary page/block/column swizzling, 8-bit/4-bit CLUT palettes, alpha-test/date-test, and framebuffer-as-texture feedback. Emulated on a dedicated **MTGS** render thread via `Nitro.Gfx` (`TextureCache` + CLUT depalettization + ROV/interlock for exotic alpha blending).

* **Memory & IOP:** 32 MB RDRAM + 16 KB Scratchpad + 4 MB user-supplied BIOS ROM, paired with the **IOP** (36.864 MHz PS1 R3000A I/O CPU + 2 MB IOP RAM + 48-voice **SPU2**) synchronized via `MultiClockScheduler` at an exact **8:1 EE:IOP** clock ratio + SIF DMA mailboxes.

### 4.3 PlayStation 3 — `Nitro.PS3` (Extracted from RPCS3)

* **Cell Broadband Engine — PPU:** 64-bit Big-Endian PowerPC @ 3.2 GHz (2 SMT threads) + 32× 128-bit VMX/AltiVec registers + OPD function descriptors. Compiled via `PowerPcFrontend` → `Nitro.Jit.Llvm` (or `Nitro.Jit.HIR`) with disk-backed **AOT module caching** on native host OS threads.

* **6× SPUs & MFC:** Six independent 3.2 GHz SIMD cores, each with 128× 128-bit registers and a private **256 KB Local Store** (`SPU_LS_SIZE = 0x40000`), communicating with main RAM exclusively via **MFC** asynchronous DMA (`MFC_GET`/`MFC_PUT`, list transfers, mailboxes, signal registers, and 128-byte atomic `GETLLAR`/`PUTLLC`).

* **RSX "Reality Synthesizer" (NV47):** 500 MHz NVIDIA GPU with 256 MB GDDR3 VRAM + IOIF-mapped XDR RAM, NV47 FIFO push-buffers (with command flattening), 128-bit VLIW Vertex & Fragment microcode, ZCULL occlusion sync, and morton-swizzled textures. Translated via `Nitro.Gfx::ShaderRecompiler` + **Async Uber-Shader Interpreter** fallback.

* **Memory & Synchronization:** 256 MB XDR + 256 MB GDDR3 mapped into a **Dual Guest+Sudo 4 GB Arena** (Guest write-watch traps vs. zero-trap Sudo access for RSX/MFC), **`ReservationTable`** (128-byte monotonic version counters for `lwarx`/`stwcx.` + `GETLLAR`/`PUTLLC` + `SPU_EVENT_LR`), `HostTimebase` (79.8 MHz), HLE **Lv2 Kernel** (1024-slot syscall table + `HandleTable`), and hybrid LLE loading of user-supplied `PS3UPDAT.PUP` `.sprx` libraries.

### 4.4 PlayStation Portable — `Nitro.PSP` (Extracted from PPSSPP)

* **Allegrex CPU & VFPU:** 32-bit little-endian MIPS32R2 (variable 1–333 MHz, default 222 MHz) + **VFPU (COP2)** with 128× 32-bit float registers arranged as 8× 4×4 matrices and a 3-register hardware prefix unit (`vpfxs`/`vpfxt`/`vpfxd`). Lifted into **`Nitro.Jit.IR`** (eliminating delay slots and statically folding VFPU prefixes) with `BlockShadow` O(1) dispatch + optional slice-interleaved **Media Engine (`MeCore`)**.

* **Graphics Engine (GE):** 166 MHz fixed-function 3D pipeline (256 command registers, 2 MB eDRAM VRAM, 8-bone skinning, hardware Bezier/Spline tessellation, CLUT palettes). Accelerated via **`VertexJit`** (compiling native unpackers per `GE_CMD_VERTEXTYPE`) and bitfield `ShaderId` → `ShaderWriter` → SPIR-V/DXIL.

* **Memory, Audio & Zero-BIOS HLE Hardware:** 32 MB (or 64 MB Slim) RAM + 2 MB VRAM (4× mirrored) + 16 KB Scratchpad in a **Masked 1 GB Arena (`0x3FFFFFFF`)**. **100% HLE Kernel** (32-bit SHA-1 NID syscalls, `sceKernelThread` multiplexed deterministically on fractional-precision `MultiClockScheduler`, 32-voice `SasSynth` VAG/ADSR audio + ATRAC3/AVC HLE) — requiring **zero proprietary Sony BIOS files**.

### 4.5 GameCube & Wii — `Nitro.GCWii` (Extracted from Dolphin)

* **Gekko / Broadway CPU:** 32-bit Big-Endian PowerPC 750 (486 MHz GC / 729 MHz Wii) with **Paired Singles (`ps0`/`ps1`)** 2-wide float SIMD, `GQR0`–`GQR7` quantized loads/stores, 16 KB L1 Locked Cache, and the 32-byte **Write Gather Pipe (`0x0C008000`)**. Uses `PowerPcFrontend` + `FastmemBackpatcher` (VEH) + XMM Paired Singles.

* **Flipper / Hollywood GX GPU:** 162/243 MHz fixed-function pipeline with **16-stage TEV combiner**, 2 MB on-die **EFB** (with CPU pixel peeks/pokes and SSBO **Bounding Box** readbacks), and Dual-Core FIFO sync (`GpuSyncBarrier`). Uses `VertexJit` + **Hybrid UberShaders & `AsyncShaderCompiler`** for stutter-free Vulkan/D3D12 rendering.

* **Dual-View Memory:** 24 MB `MEM1` (+ 16 MB ARAM on GC, or + 64 MB `MEM2` on Wii) mapped into **Dual Physical (`m_physical_base`) + BAT-Mirrored Logical (`m_logical_base`) 4 GB Arenas** with templated `MmioBus`.

* **Audio DSP & Peripherals:** 81 MHz 16-bit Macronix DSP (**Dual-Mode**: fast `DspHle` AX/Zelda ucodes + cycle-accurate `DspLle` JIT), Flipper MMIO (`PI`/`VI`/`MI`/`AI`/`DI`/`EXI`/`SI`), and Wii's ARM926EJ-S **Starlet HLE IOS** (`WII_IPC`, `/dev/fs`, `/dev/es`, `/dev/di`, Bluetooth **Wiimote**), booting discs cleanly via HLE BS2/IOS with zero proprietary IPL/NAND required.

### 4.6 Original Xbox — `Nitro.Xbox` (Extracted from xemu)

* **CPU (Pentium III 733 MHz, 32-Bit x86):** Ring-0 flat x86 + SSE executed **natively on host Windows x86-64 silicon** via **`Nitro.Cpu::HypervisorBackend` (Windows Hypervisor Platform `WHPX`)**, trapping only on MMIO/PIO/IRQ exits (zero software x86 JIT overhead).

* **NV2A GPU (GeForce 3 Derivative @ 233 MHz):** Modular BAR0 (`0xFD000000`) register blocks (`PMC`, `PFIFO`, `PGRAPH` Kelvin 3D `0x0097`, `PFB`, `PCRTC`, `PTIMER`), 128-bit programmable VLIW Vertex Shaders + 4 Texture Shaders + **8-stage NVIDIA Register Combiners** translated to SPIR-V/DXIL, with UMA dirty-page surface caching and GPU compute deswizzling.

* **Memory & Hardware:** **64 MB DDR UMA** (128 MB devkit) mapped directly via `WHvMapGpaRange`, **MCPX APU** (256-voice Xbox ADPCM/SVF/3D HRTF `VoiceProcessor` + dual 24-bit **Motorola DSP56300** cores with x64 JIT + AC'97 `ACI`), PCI/ACPI/PIT/RTC/SMBus (`SMC`, Conexant/Focus/Xcalibur encoders, auto-generated 256 B EEPROM), Dual IDE (virtual FATX HDD + `.xiso` DVD), USB OHCI (`XID` gamepads), and `NVNet` Ethernet. Full LLE boot via user-supplied MCPX + Flash BIOS ROM (or open-source Cromwell for testing).

### 4.7 Xbox 360 — `Nitro.Xbox360` (Extracted from Xenia)

* **Xenon CPU:** 3-core / 6-SMT-thread 64-bit Big-Endian PowerPC @ 3.2 GHz with **VMX128** (128× 128-bit vector registers, `vdot3fp`/`vdot4fp`, `vupkd3d128`). Uses shared `PowerPcFrontend` + `Vmx128Lifter` → **13-pass SSA `Nitro.Jit.HIR`** → x86-64/AVX2 on native host threads, timed by 50 MHz `HostTimebase`.

* **Xenos GPU (500 MHz ATI Unified Shaders + 10 MB EDRAM):** ATI PM4 `Type0`–`Type3` command processor, 96-bit VLIW unified microcode (`vfetch`, `tfetch`, `memexport`, hardware tessellation), translated via **Direct Binary Shader Emission** (binary **DXBC** for D3D12 / binary **SPIR-V** for Vulkan — zero GLSL/HLSL text parsing). Emulates the **10 MB tiled EDRAM** via D3D12 **ROV** / Vulkan Fragment-Shader-Interlock `ByteAddressBuffer` (plus native RT scaling path) and mirrors 512 MB RAM into `GpuSharedMemory`.

* **Memory & Zero-BIOS Hardware:** 512 MB unified GDDR3 mapped via **`MultiHeapArena`** (4 GB aliased virtual heaps `vA0000000`/`vC0000000`/`vE0000000` + 512 MB contiguous physical view + VEH write-watch), **256-context `XmaDecoder`** (XMA1/XMA2 → 48 kHz XAudio2), and **100% HLE NT Kernel** (`xboxkrnl.exe` + `xam.xex` ordinal exports, `XexModule` LZX loader, XInput) requiring **zero proprietary Xbox 360 BIOS or NAND files**.

### 4.8 Nintendo Switch Companion Profile — `Nitro.Switch` (Extracted from Lichii)

* **Hardware Summary:** 4-core (6-core NX2) ARMv8-A Cortex-A57 (1.02 GHz, 19.2 MHz `CNTPCT_EL0`) via `AArch64Frontend` → `Nitro.Jit.HIR` (or permissive `0BSD` Dynarmic) + AOT pre-compilation; 39-bit (512 GB) sparse CPU fastmem + 40-bit Maxwell GMMU over 4 GB DRAM; Maxwell 3D/Compute + MME Macro JIT → SSA `ShaderRecompiler` (direct SPIR-V + vendor workarounds) on Vulkan; HLE Horizon OS microkernel + CMIF services (`nvdrv`, `vi`, `hid`, `audren`, `fs`) + 5 ms ADSP/`libopus` audio (user-supplied keys/firmware only).

## 5. Master System Architecture Diagram

```
flowchart TB
    subgraph HOST["Existing Nitro Console Application (C# / .NET Windows — UI Unchanged)"]
        UI["Existing UI, Game Library & Console Selector"]
        SVC["Headless Services (Lichii Pattern)\n3-Tier Switchable Config | FirmwareManager | ContentManager | ModManager"]
        HWND["Viewport HWND + EmuThread Interop (IConsoleCore C ABI)"]
    end

    subgraph CORE["NitroCore — Shared Native C++20 Universal Emulation Framework"]
        MEM["Nitro.Memory & Bus\nVirtualMemoryArena (7 Modes) | VEH Backpatch | ReservationTable | MmioBus | PciBus"]
        CPU["Nitro.Jit & Cpu\nLinear IR + BlockShadow | 13-Pass SSA HIR (PPC + AArch64) | LLVM AOT | WHPX"]
        GFX["Nitro.Gfx\nAbstractGfx (Vulkan/D3D12) | Direct SPIR-V/DXBC Recompiler | Hybrid UberShaders | VertexJit | ROV | GpuSharedMemory"]
        TIM["Nitro.Timing & Sync\nMultiClockScheduler (Cycle) | HostTimebase (Wall-Clock) | GpuSyncBarrier | AddressArbiter"]
        KRN["Nitro.Kernel & IO\nHandleTable | VfsManager | IpcDispatcher | StateSerializer/Rewind | Nitro.Audio | Nitro.Input | DiscIO/BlockDevice"]
    end

    subgraph PROFILES["Isolated Console Hardware Profiles (On-Demand — Only 1 Active per Session)"]
        PS1["Nitro.PS1\n(DuckStation)"]
        PS2["Nitro.PS2\n(PCSX2)"]
        PS3["Nitro.PS3\n(RPCS3)"]
        PSP["Nitro.PSP\n(PPSSPP)"]
        GCW["Nitro.GCWii\n(Dolphin)"]
        XBX["Nitro.Xbox\n(xemu)"]
        X360["Nitro.Xbox360\n(Xenia)"]
        NSW["Nitro.Switch\n(Lichii)"]
    end

    UI --> SVC --> HWND
    HWND --> PS1 & PS2 & PS3 & PSP & GCW & XBX & X360 & NSW
    PS1 & PS2 & PS3 & PSP & GCW & XBX & X360 & NSW --> CORE

```

## 6. Technology Strategy, Licensing & Phased Master Roadmap

### 6.1 Technology Stack by Layer

* **Host Integration & Services:** C# / .NET 8+ (existing Nitro Console application, `P/Invoke` to `IConsoleCore`, 3-tier JSON/INI settings, firmware/content/mod managers).

* **Emulation Framework & Console Cores:** Native **C++20** (MSVC / Clang-CL on Windows x64), AVX2/FMA3 SIMD intrinsics, Windows `VirtualAlloc2`/`MapViewOfFile3`/VEH, and **`WinHvPlatform.dll` (WHPX)** for Original Xbox.

* **Permissive Upstream Libraries Only:** `Xbyak` / `AsmJit` (BSD-3 / Zlib), `LLVM` (Apache-2.0 w/ LLVM Exception), `Dynarmic` (`0BSD`), `VulkanMemoryAllocator` / `DirectX-Headers` (MIT), `glslang` / `SPIRV-Tools` / `DXC` (BSD-3 / Apache-2.0), `cubeb` (ISC), `libopus` / `libchdr` / `zstd` / `lz4` (BSD). **Zero GPL/LGPL-static/CC-BY-NC-ND/PolyForm code copied.**

### 6.2 Recommended Build Order for Nitro Console

1. **Milestone 1 — `NitroCore` Foundation & Host Bridge:** Build `IConsoleCore` C ABI, `HWND` viewport bridge, `EmuThread`, 3-tier `SwitchableSetting` config, `VirtualMemoryArena`, `MultiClockScheduler`, `Nitro.Gfx` (Vulkan + D3D12), and `Nitro.Audio` (WASAPI/XAudio2).

2. **Milestone 2 — Retro & Handheld Profiles (`Nitro.PS1` → `Nitro.PSP` → `Nitro.PS2`):** Prove `Nitro.Jit.IR`, `BlockShadow`, `VertexJit`, `ShaderWriter`, `StateSerializer`/Rewind, and `SpscRingBuffer` (MTGS/MTVU).

3. **Milestone 3 — PowerPC & Hypervisor Generation (`Nitro.GCWii` → `Nitro.Xbox` → `Nitro.Xbox360`):** Stand up `PowerPcFrontend`, `FastmemBackpatcher`, Hybrid UberShaders, `WHPX` virtualization, 13-pass `Nitro.Jit.HIR`, direct binary DXBC/SPIR-V emission, and D3D12 ROV EDRAM.

4. **Milestone 4 — Asymmetric & Modern 64-Bit Profiles (`Nitro.PS3` → `Nitro.Switch`):** Add `ReservationTable`, Dual Guest+Sudo & 39-bit sparse arenas, `LlvmAotCache`/`AotPrecompiler`, Cell SPU/RSX, and ARMv8/Maxwell/Horizon OS.