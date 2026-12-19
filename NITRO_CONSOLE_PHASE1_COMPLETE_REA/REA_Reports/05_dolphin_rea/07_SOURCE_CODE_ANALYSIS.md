# 07 — Source Code Deep-Dive & Execution Trace (Dolphin)

**Analyzed Commit:** `2a1bcd932f370a4f315ea4599426a4bc6c4a5661` (`2026-12-19`)

---

## 1. Master Source-to-Subsystem Reference Map

| Subsystem | Verified File Path | Key Classes / Symbols | Responsibility & Interactions |
| :--- | :--- | :--- | :--- |
| **System Ownership** | `Source/Core/Core/Core.{h,cpp}`, `BootManager.{h,cpp}` | `Core::System` | Dependency-injected root owning all subsystems (zero global singletons) |
| **PowerPC CPU State** | `Source/Core/Core/PowerPC/PowerPC.{h,cpp}`, `Gekko.h`, `ConditionRegister.{h,cpp}` | `PowerPCState`, `gpr[32]`, `ps0`/`ps1`, `spr[1024]`, `CoreMode` | 32-bit Big-Endian Gekko/Broadway state with Paired Singles and 1024 SPRs |
| **x64 PowerPC JIT** | `Source/Core/Core/PowerPC/Jit64/Jit.{h,cpp}`, `PPCAnalyst.{h,cpp}`, `Jit_Paired.cpp`, `Jit_LoadStore*.cpp` | `Jit64`, `PPCAnalyst`, `RegCache` | Block liveness analysis, XMM Paired-Single allocation, VEH fastmem backpatching |
| **Dual-View Memory** | `Source/Core/Core/HW/Memmap.{h,cpp}`, `MMIO.{h,cpp}`, `MMIOHandlers.h`, `Core/MemTools.{h,cpp}` | `MemoryManager`, `m_physical_base`, `m_logical_base`, `MMIO::Mapping` | Physical + BAT-mirrored Logical 4 GB virtual arenas, templated MMIO routing, VEH backpatching |
| **Timing & Clocks** | `Source/Core/Core/CoreTiming.{h,cpp}`, `Core/HW/SystemTimers.{h,cpp}` | `TIMER_RATIO` (`12`), `TimeBaseTick`, `SystemTimers::Mode` (`GC`/`Wii`) | 486/729 MHz deterministic cycle scheduler |
| **Write Gather Pipe & FIFO** | `Source/Core/Core/HW/GPFifo.{h,cpp}`, `VideoCommon/Fifo.{h,cpp}`, `CommandProcessor.{h,cpp}` | `GPFifoManager`, `GATHER_PIPE_PHYSICAL_ADDRESS` (`0x0C008000`), `FifoManager`, `SyncGPUReason` | 32-byte burst geometry pipe feeding Dual-Core GX FIFO |
| **GX State & Vertex JIT** | `VideoCommon/BPMemory.{h,cpp}`, `XFMemory.{h,cpp}`, `CPMemory.{h,cpp}`, `VertexLoaderX64.{h,cpp}` | `VertexLoaderX64`, `VertexLoaderManager`, `OpcodeDecoding` | Parses GX opcodes and JIT-compiles x64 vertex unpackers per `VAT`/`VCD` |
| **Hybrid UberShaders** | `VideoCommon/UberShaderVertex.{h,cpp}`, `UberShaderPixel.{h,cpp}`, `AsyncShaderCompiler.{h,cpp}`, `ShaderCache.{h,cpp}` | `AsyncShaderCompiler`, `UberShader*`, `VertexShaderGen`, `PixelShaderGen` | Zero-stutter UberShader fallback while specialized TEV/XF shaders compile asynchronously |
| **Graphics RHI** | `VideoCommon/AbstractGfx.{h,cpp}`, `VideoBackends/{Vulkan,D3D12,D3D,Metal,OGL,Software}/` | `AbstractGfx`, `AbstractPipeline`, `AbstractTexture`, `FramebufferManager` | Clean multi-API abstraction over Vulkan, D3D12, D3D11, Metal, OpenGL |
| **Audio DSP (HLE/LLE)** | `Core/HW/DSP.{h,cpp}`, `Core/HW/DSPHLE/`, `Core/HW/DSPLLE/`, `Core/DSP/DSPCore.{h,cpp}`, `Core/DSP/Jit/` | `DSPCore`, `DSPAccelerator`, `AudioInterface` | Dual-mode Macronix 16-bit DSP (HLE ucodes + LLE DSP JIT) and 16 MB ARAM DMA |
| **Wii Starlet / IOS HLE** | `Core/IOS/IOS.{h,cpp}`, `Core/HW/WII_IPC.{h,cpp}`, `Core/IOS/{FS,ES,DI,USB,Network,SDIO,STM}/` | `IOS::EmulationKernel`, `IPCCommandType`, `IPC_OVERHEAD_TICKS` | HLE ARM926EJ-S IOS microkernel servicing `/dev/*` IPC requests |
| **Disc & Audio Output** | `Source/Core/DiscIO/*`, `Source/Core/AudioCommon/*` | `Blob`, `FileSystemGCWii`, `AudioCommon::Mixer`, `WASAPIStream`, `CubebStream` | ISO/RVZ/WIA/WBFS disc streaming and multi-backend audio mixing |

---

## 2. End-to-End Execution Trace: Gekko/Broadway → Gather Pipe → GX FIFO → Hybrid UberShader → Vulkan/D3D12

1. **PowerPC Execution (`Jit64` + `m_logical_base`):**
   - `Jit64` runs compiled x86-64 blocks using `PPCAnalyst` liveness metadata and XMM Paired Singles (`Jit_Paired.cpp`).
   - Normal RAM loads/stores access `[m_logical_base + ea]` directly (byte-swapped via `movbe`). First-time MMIO hits trigger VEH `BackPatch()` once and never fault again.
2. **Geometry Streaming (`GPFifoManager` → `FifoManager`):**
   - Game code writes packed vertex streams and GX register commands to `0xCC008000` (`GATHER_PIPE_PHYSICAL_ADDRESS = 0x0C008000`).
   - `GPFifoManager::FastWrite*` buffers bytes and bursts 32-byte chunks into the GX FIFO ring buffer read concurrently by the GPU thread (`FifoManager`).
3. **GX Decoding & JIT Vertex Unpacking (`OpcodeDecoding` → `VertexLoaderX64`):**
   - The GPU thread parses `CP`/`XF`/`BP` register writes and vertex draw primitives.
   - `VertexLoaderManager` invokes the JIT-compiled `VertexLoaderX64` kernel for the current vertex format, unpacking quantized 8/16-bit attributes into a host GPU vertex buffer.
4. **Hybrid UberShader & `AbstractGfx` Submission (`AsyncShaderCompiler` → `Vulkan`/`D3D12`):**
   - `ShaderCache` hashes the active 16-stage TEV + XF lighting state.
   - On a miss, `AbstractGfx` immediately binds the precompiled **`UberShaderVertex` + `UberShaderPixel`** pipeline (zero stutter) while `AsyncShaderCompiler` compiles the specialized GLSL/HLSL shader in the background.
   - Draws render into the virtualized **EFB** (`FramebufferManager`), then copy to **XFB** for VI scanout (`VideoInterface.cpp`).
5. **Audio & Wii IPC (`CoreTiming` → `DSPHLE`/`DSPLLE` + `IOS::EmulationKernel`):**
   - When `downcount <= 0`, `CoreTiming::Advance()` triggers VI VBlank interrupts, AI audio DMA mixing (`AudioCommon::Mixer`), and asynchronous Wii `WII_IPC` replies (`IOS::EmulationKernel::HandleIPCEvent`).
