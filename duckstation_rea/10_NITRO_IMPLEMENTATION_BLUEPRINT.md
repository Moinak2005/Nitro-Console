# 10 — Nitro Console Independent Implementation Blueprint

**Objective:** Translate the architectural principles extracted from DuckStation into a clean-room, independent PlayStation 1 hardware core hosted natively inside the **existing Nitro Console Windows application**—without redesigning Nitro Console's UI, creating a separate launcher, or depending on any external emulator binary.

---

## 1. Host Application Integration Architecture

Nitro Console's existing Windows application (UI, Game Library, Console Selection, Application Services) remains the single host process. Emulation executes inside a native C++20 engine DLL (`NitroCore.dll`) loaded in-process via a thin, versioned C ABI (`nitro_core_api.h`) wrapped by a C#/.NET interop layer (`Nitro.Emulation.Host`):

```text
Nitro Console (Existing Windows App — C# / .NET)
├── Existing UI / Game Library / Console Selection / Settings Services
├── Managed Interop Bridge (Nitro.Emulation.Host — P/Invoke / LibraryImport)
│   └── Controls session lifecycle, HWND/SwapChain surface binding, input state, BIOS paths
└── Native Emulation Engine (NitroCore.dll — C++20 / C)
    ├── Universal Emulation Framework (Nitro.Framework)
    │   ├── Session & Profile Registry (lazy factory: instantiates ONLY selected console)
    │   ├── VirtualMemoryArena + Windows VEH Fastmem Manager
    │   ├── EventScheduler (64-bit discrete-event timing engine)
    │   ├── JitInfrastructure (2-level PC LUT, Near/Far RWX arenas, Block Linker, X64 Emitter)
    │   ├── Nitro.Gfx (DirectX 12 primary + Vulkan secondary, RenderThread, Shader/PSO Cache)
    │   ├── Nitro.Audio (WASAPI / XAudio2 lock-free ring buffer + resampler)
    │   ├── Nitro.Input (XInput / WGI / RawInput normalized virtual ports)
    │   ├── Nitro.Media (CUE/BIN, ISO, CHD via libchdr, async reader)
    │   └── Nitro.State (Bidirectional versioned serializer + memory snapshot ring)
    └── Console Hardware Profiles (isolated, zero global cross-contamination)
        ├── Nitro.PS1 (PlayStation 1 — FIRST IMPLEMENTATION)
        ├── Nitro.PS2 (Future — post-PCSX2 REA)
        ├── Nitro.PS3 / Nitro.PSP / Nitro.GCWii / Nitro.Xbox / Nitro.Xbox360 / Nitro.Switch
        └── ...
```

### Strict Session Isolation Guarantee
- Unlike DuckStation's global C++ namespaces (`CPU::g_state`, `Bus::g_bus`), **every console profile in Nitro Console encapsulates its entire machine state inside a heap-allocated `IConsoleCore` instance** (e.g., `std::unique_ptr<Ps1Machine>`).
- When the user selects a PS1 game in Nitro Console's existing UI, `NitroCore_CreateSession(NITRO_CONSOLE_PS1, &config)` initializes **only** `Ps1Machine` and its required Universal Framework services (4 GB virtual arena, D3D12/Vulkan PS1 pipelines, 44.1 kHz audio stream). No PS2/PS3/Xbox/Switch memory, shaders, or threads are allocated.
- On session stop, `NitroCore_DestroySession()` releases the 4 GB fastmem reservation, JIT arenas, VRAM textures, and worker threads cleanly back to Windows.

---

## 2. Technology & Language Strategy (Per Subsystem)

| Subsystem | Recommended Technology | Rationale |
| :--- | :--- | :--- |
| **Existing Nitro Console App & Integration** | **C# / .NET** (`LibraryImport` source-generated P/Invoke) | Preserves the existing Nitro Console application, UI, and game library with zero marshaling overhead on frame ticks. |
| **Universal Emulation Framework** | **C++20** (compiled with MSVC / Clang-CL, `/O2 /arch:AVX2`) | Deterministic memory layout, zero GC pauses, direct Windows `VirtualAlloc2`/VEH/DXGI/WASAPI access, and template-driven zero-overhead abstractions. |
| **PS1 CPU Interpreter, GTE, Bus, DMA, SPU, CD-ROM, MDEC** | **C++20** (with C ABI boundary) | Cycle-accurate integer bitfields, tight hot-loop branch predictability, and direct pointer access to guest RAM/VRAM. |
| **JIT Recompiler (PS1 R3000A → x64)** | **C++20 + Xbyak** (BSD-3-Clause) or **AsmJit** (Zlib) | Clean-room x64 machine-code emitter with permissive licensing; avoids C# CLR overhead and enables VEH fastmem backpatching. |
| **Host Graphics Backend** | **DirectX 12** (primary, via `D3D12MA` MIT) + **Vulkan** (secondary) | Native Windows 10/11 performance, first-class Rasterizer Ordered Views (ROVs) for exact PS1 mask-bit/blending, and seamless embedding into Nitro Console's existing Windows viewport (`IDXGISwapChain3` / `SwapChainPanel`). |
| **Shader Compilation** | **DXC** (DirectX Shader Compiler, Apache-2.0 w/ LLVM exception) + **shaderc / SPIRV-Cross** (Apache-2.0) | Compiles dynamically synthesized PS1 VRAM/CLUT/transparency shaders to DXIL/SPIR-V and caches PSOs on disk. |
| **Software Rasterizer & DSP Acceleration** | **C++20 + x64 SIMD (SSE4.2 / AVX2)** | Accelerates reference PS1 software rasterization, MDEC 8×8 IDCT, and SPU ADPCM/reverb mixing. |
| **Disc Containers & Audio Output** | **libchdr** (BSD-3-Clause) + **WASAPI / XAudio2** (Windows SDK) | Native Windows low-latency audio and industry-standard compressed CHD/CUE/BIN disc support without restrictive licenses. |

---

## 3. Clean-Room Phased Implementation Roadmap (Nitro.PS1)

### Phase 1: Universal Framework Foundation
1. Define `nitro_core_api.h` C ABI and C# `Nitro.Emulation.Host` bindings to the existing Nitro Console viewport, input, and settings services.
2. Implement `Nitro::Timing::EventScheduler`, `Nitro::Memory::VirtualMemoryArena` (with Windows VEH handler), `Nitro::State::Serializer`, `Nitro::Audio::WasapiStream`, and `Nitro::Gfx::D3D12Device`.

### Phase 2: PS1 Minimum Bootable Core (BIOS → Shell)
1. Implement `Ps1BiosLoader` (user-supplied 512 KB BIOS verification + region detection), `Ps1Bus` (2 MB RAM, Scratchpad, BIOS, MMIO routing), and `Ps1InterruptController`.
2. Implement clean-room `R3000ACpu` **reference interpreter** (MIPS-I ISA, COP0, load/branch delay slots, I-Cache) and `Ps1TimerUnit`.
3. Implement `Ps1GpuFrontend` (GP0/GP1, CRTC) + `Ps1SwRenderer` (bit-exact 16-bit software rasterizer) and `Ps1DmaController` (7 channels).
4. **Milestone:** Boot legitimate user-supplied PS1 BIOS cleanly to the PlayStation Memory Card / CD Player shell with accurate VBlank/HBlank timing.

### Phase 3: Full Playable Console (Games, Audio, FMV, Peripherals)
1. Implement `Ps1GteUnit` (COP2 3D fixed-point math), `Ps1CdromController` + `OpticalDiscImage` (CUE/BIN/CHD + async reader), `Ps1SpuUnit` (24 ADPCM voices, reverb, IRQ9), `Ps1MdecUnit` (FMV decoding), and `Ps1PadBus` (Digital/DualShock controllers + 128 KB Memory Cards).
2. **Milestone:** Boot and play commercial 2D and 3D PS1 titles end-to-end on the software renderer + interpreter with save states and memory card persistence.

### Phase 4: High-Performance JIT & Hardware GPU Renderer
1. Build `Nitro::Jit` (2-level PC LUT, Near/Far arenas, block linker, register allocator, VEH fastmem backpatcher) and the `R3000AX64Recompiler` backend.
2. Build `Ps1HwRenderer` on `Nitro::Gfx::D3D12Device` (upscaled VRAM texture, dirty-rect tracking, CLUT/semi-transparency/mask-bit HLSL shader generator, ROV/dual-source blend, PSO disk cache).
3. Add optional **Precision Geometry Tracker (PGXP-equivalent)** and per-game compatibility overrides.
4. **Milestone:** Full-speed upscaled 3D gameplay with zero regression against the Phase 2–3 software/interpreter oracle.
