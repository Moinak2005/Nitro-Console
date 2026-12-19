# 08 — Universal Components (Category 1 & Shared Category 3)

**Purpose:** Classify architectural components discovered in DuckStation that are **console-agnostic** and should be built once inside **Nitro Console's Universal Emulation Framework** for reuse across PlayStation 1, PlayStation 2, PlayStation 3, PSP, GameCube/Wii, Original Xbox, Xbox 360, Nintendo Switch, and future console profiles.

---

## 1. Category 1: Universal Infrastructure

| Universal Subsystem | Architectural Role in Nitro Console | DuckStation Reference Concept | Multi-Console Applicability |
| :--- | :--- | :--- | :--- |
| **1. Console Session & Profile Contract (`IConsoleCore`)** | Uniform lifecycle API (`Initialize`, `Reset`, `RunFrame`, `Pause`, `Shutdown`, `SerializeState`, `GetVideoSurface`, `PushInput`) allowing Nitro Console's existing UI to load *only* the selected console's hardware profile. | `System` namespace lifecycle (`src/core/system.{h,cpp}`) | **All consoles** (PS1 through Switch). |
| **2. Virtual Memory Arena & Page-Fault Manager** | OS-level 64-bit virtual address reservation (`VirtualAlloc2` / `MapViewOfFile3` on Windows), mirror views, per-page write protection, and Vectored Exception Handler (VEH) fault routing. | `Bus::AllocateMemory`, `PageFaultHandler` (`util/page_fault_handler.{h,cpp}`) | **All consoles** (32-bit 4 GB arenas for PS1/PS2/PSP/GC/Wii/Xbox/Xbox 360; 64-bit guest VA ranges for Switch/PS3). |
| **3. Discrete-Event Timing Engine** | 64-bit global tick clock, intrusive doubly-linked event list, CPU downcount ceiling, `InvokeEarly()` catch-up, and rational numerator/denominator clock scaling. | `TimingEvent`, `TimingEvents` (`core/timing_event.{h,cpp}`) | **All consoles** (single-clock directly; multi-core consoles attach per-core slices to the same global timebase). |
| **4. Host Graphics API Abstraction (`Nitro::Gfx`)** | Unified DirectX 12 (primary Windows) + Vulkan (secondary) device, command lists, ring/stream buffers, descriptor heap managers, swapchain integration with Nitro's existing window, and render thread decoupling. | `GPUDevice`, `D3D12Device`, `VulkanDevice`, `VideoThread` (`util/gpu_device.h`, `core/video_thread.h`) | **All consoles** (every console GPU backend targets this single host layer). |
| **5. Shader Compilation & Disk Pipeline Cache** | Runtime shader translation/compilation (HLSL/DXC or GLSL→SPIR-V via `shaderc`/`SPIRV-Cross`), versioned binary PSO/pipeline cache on disk, and async pipeline pre-warming to eliminate shader stutter. | `ShaderGen`, `SPIRVModule`, `shader_cache_version.h` (`util/shadergen.{h,cpp}`) | **All consoles** (essential for PS2, PS3, Xbox 360, Switch, and upscaled PS1). |
| **6. Host Audio Output & Resampling Pipeline** | Lock-free PCM ring buffer, low-latency Windows audio backend (WASAPI / XAudio2 / Cubeb), dynamic pitch/time-stretch rate control to prevent buffer underruns/overruns. | `CoreAudioStream`, `XAudio2AudioStream`, `CubebAudioStream` (`util/audio_stream.{h,cpp}`) | **All consoles** (each console's SPU/DSP simply pushes stereo/5.1 PCM frames). |
| **7. Unified Input & Haptics Bridge** | Host controller polling (XInput, Windows.Gaming.Input, RawInput, SDL3) mapped into abstract digital/analog/rumble/lightgun channels consumed by each console's peripheral bus. | `InputManager`, `XInputSource`, `SDLInputSource` (`util/input_manager.{h,cpp}`) | **All consoles** (Nitro Console UI configures bindings once; console cores read normalized virtual ports). |
| **8. Bidirectional Save-State & Runahead Framework** | Versioned binary serializer (`StateSerializer`) supporting compressed disk snapshots and zero-allocation in-memory ring snapshots for rewind/runahead. | `StateWrapper`, `SaveStateBuffer`, `MemorySaveState` (`util/state_wrapper.{h,cpp}`) | **All consoles** (larger RAM footprints on PS3/Switch can disable rewind while keeping disk save states). |
| **9. Optical & Media Container Layer** | Read-only container parsers (CUE/BIN, ISO, CHD via `libchdr`, PBP, M3U) + background async sector prefetcher + content hashing (SHA-1/MD5/xxHash) for game database lookup. | `CDImage`, `CDROMAsyncReader`, `ISOReader` (`util/cd_image*.cpp`) | **PS1, PS2, PSP, Saturn, Dreamcast, GameCube/Wii, Xbox** (extendable to Blu-ray/XCI/NSP). |
| **10. Logging, Debugging & Compatibility Database** | Structured channel logging, GDB remote stub interface, deterministic frame-dump/headless regression runner, and per-title compatibility YAML/JSON overrides. | `Log`, `GDBServer`, `GameDatabase`, `duckstation-regtest` | **All consoles**. |

---

## 2. Category 3 (Shared): Reusable Optimization Infrastructure

| Optimization Technique | Why It Is Shareable Across Consoles | Implementation Notes for Nitro Console |
| :--- | :--- | :--- |
| **Two-Level PC → Host Code LUT** | O(1) indirect jump dispatch works for any fixed-width or aligned-instruction guest ISA (MIPS, PowerPC, ARM64). | Parameterize shift/mask by minimum guest instruction alignment (4 bytes for MIPS/PPC/ARM64; 1 byte for x86 Original Xbox). |
| **Near / Far JIT Code Buffers** | Separating hot block bodies from slow-path stubs/thunks maximizes host CPU I-cache hit rate regardless of guest ISA. | Allocate paired executable RWX/W^X arenas per active console session; free completely on session shutdown. |
| **VEH-Driven Fastmem Backpatching** | Optimistic inline memory loads/stores with one-time fault-to-thunk patching eliminates software address decoding overhead on RAM accesses. | Shared `FastmemBackpatcher` table mapping host RIP → guest access descriptor; console profile supplies the slow-path thunk generator. |
| **Direct Block Linking** | Patching direct `JMP` instructions between compiled basic blocks avoids dispatcher round-trips on tight loops across every guest architecture. | Store outgoing/incoming link records per `JitBlock` so page invalidation cleanly unlinks targets. |
| **Code-Page Write Protection (SMC Tracking)** | Using OS read-only page faults to detect self-modifying code or DMA overwrites into executable RAM is identical across consoles. | Maintain a per-4KB-page intrusive list of compiled blocks inside `VirtualMemoryArena`. |
| **Host SIMD Math Primitives (`Nitro::Simd`)** | Clean wrapper over SSE4.2 / AVX2 / AVX-512 (on Windows x64) accelerates software rasterizers, audio mixing, MDEC IDCT, and vector co-processors (PS1 GTE, PS2 VU0/VU1, PS3 SPU, Xbox 360 VMX128). | Header-only C++20 SIMD vector types (analogous to DuckStation's `common/gsvector*.h`). |
| **Dirty-Rectangle VRAM/Texture Hazard Tracking** | Tracking written vs. rendered rectangles to minimize CPU↔GPU and render-target-to-texture barriers applies to PS1, PS2 GS, PSP GE, and GameCube EFB. | Shared `RectTracker` / interval-tree utility in `Nitro::Gfx`. |
