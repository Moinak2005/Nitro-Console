# 07 — Source Code Analysis & Execution Flow Traces

**Research Subject:** DuckStation (`https://github.com/stenzek/duckstation.git`, commit `db9e9802afde5bc69f81d604e4974e4b25055d81`)  
**Scope:** Verified source paths, classes/namespaces, functions, responsibilities, component relationships, design patterns, and clean-room Nitro Console equivalents.

---

## 1. Subsystem-to-Source Master Map

| Subsystem | Source Files (`src/`) | Key Classes / Namespaces & Functions | Primary Responsibility & Relationships | Nitro Console Independent Implementation |
| :--- | :--- | :--- | :--- | :--- |
| **System Orchestrator** | `core/system.{h,cpp}`, `core/core.{h,cpp}` | `System::BootSystem`, `System::Initialize`, `System::Execute`, `System::DoState`, `System::Throttle`, `System::ShutdownSystem` | Top-level lifecycle manager coordinating BIOS loading, disc detection, subsystem init/reset, main loop, throttling, and save states. | `Nitro::Core::IConsoleSession` + `Nitro::PS1::Ps1System` instantiated on-demand by Nitro Console's C# host via native C ABI. |
| **Timing Scheduler** | `core/timing_event.{h,cpp}` | `TimingEvent`, `TimingEvents::{RunEvents, UpdateCPUDowncount, SortEvent, DoState}` | Intrusive doubly-linked event queue driving all hardware clocks and CPU downcount ceilings. | `Nitro::Timing::EventScheduler` in the Universal Emulation Framework. |
| **CPU Core & Interpreter** | `core/cpu_core.{h,cpp}`, `core/cpu_types.{h,cpp}` | `CPU::State`, `CPU::Execute`, `CPU::FetchInstruction`, `CPU::RaiseException`, `CPU::SetIRQRequest` | MIPS R3000A state (GPRs, COP0, GTE regs, scratchpad, I-Cache, load/branch delays) and reference interpreter. | `Nitro::PS1::R3000ACpu` with clean-room MIPS-I decoder and reference interpreter. |
| **CPU Code Cache** | `core/cpu_code_cache.{h,cpp}`, `core/cpu_code_cache_private.h` | `CPU::CodeCache::{Execute, InvalidateBlocksWithPageIndex, HandleFastmemException, BackpatchLoadStore}`, `Block`, `CodeLUTArray` | 2-level PC→host code LUT, near/far JIT arenas, block linking, SMC invalidation, and OS page-fault fastmem backpatching. | `Nitro::Jit::CodeCache` + `Nitro::Jit::FastmemManager` (Universal Framework). |
| **CPU Recompiler** | `core/cpu_recompiler*.{h,cpp}` *(PolyForm-Strict-1.0.0)* | `CPU::Recompiler`, `X64Recompiler`, `ARM64Recompiler`, `ARM32Recompiler`, `RISCV64Recompiler` | Target-independent register allocation, liveness/constant propagation, delay-slot swapping, and native emission (Xbyak/VIXL/Biscuit). | Clean-room `Nitro::Jit::IrBuilder` + `Nitro::Jit::X64Emitter` (Windows x64 using MIT/BSD Xbyak or AsmJit). |
| **GTE Co-Processor** | `core/gte.{h,cpp}`, `core/gte_types.h` | `GTE::{Reset, ReadRegister, WriteRegister, ExecuteInstruction, GetInstructionImpl}` | Fixed-point 3D matrix/vector math (RTPS, RTPT, NCLIP, MVMVA, etc.) with cycle latency accounting. | Clean-room `Nitro::PS1::GteUnit` with optional SIMD acceleration. |
| **PGXP Precision** | `core/cpu_pgxp.{h,cpp}` | `CPU::PGXPValue`, `CPU::PGXP::{GTE_RTPS, GTE_NCLIP, GetPreciseVertex, CPU_LW, CPU_SW}` | Shadow floating-point vertex/depth tracking across GTE, CPU GPRs, and RAM to eliminate PS1 polygon jitter. | Optional `Nitro::PS1::PrecisionGeometryTracker` enhancement module. |
| **Memory & Bus** | `core/bus.{h,cpp}`, `util/page_fault_handler.{h,cpp}` | `Bus::Globals`, `Bus::{AllocateMemory, MapFastmemViews, SetRAMCodePage, GetMemoryHandlers, GetDMARAMTickCount}` | Physical/virtual address routing, 4 GB mmap fastmem arena, LUT fallback, waitstates, and code-page write protection. | `Nitro::Memory::VirtualArena` (Universal) + `Nitro::PS1::Ps1Bus` (Console-Specific). |
| **DMA Controller** | `core/dma.{h,cpp}` | `DMA::{ReadRegister, WriteRegister, SetRequest, CompleteTransfer, HaltTransfer, UnhaltTransfer}` | 7-channel DMA engine (MDECin/out, GPU, CDROM, SPU, PIO, OTC), linked-list traversal, and cycle stealing. | `Nitro::PS1::DmaController` coupled to `Ps1Bus` and `EventScheduler`. |
| **Interrupt Controller** | `core/interrupt_controller.{h,cpp}` | `InterruptController::{SetLineState, ReadRegister, WriteRegister, UpdateCPUInterruptRequest}` | 11-line IRQ aggregator (`I_STAT`/`I_MASK`) driving CPU COP0 `IP2`. | `Nitro::PS1::InterruptController`. |
| **Timers** | `core/timers.{h,cpp}` | `Timers::{SetGate, AddTicks, CompensateForLateIRQ, ReadRegister, WriteRegister}` | 3 × 16-bit hardware counters with external clocks (Dotclock/HBlank/Sysclk÷8) and lazy event sync. | `Nitro::PS1::TimerUnit`. |
| **GPU Frontend** | `core/gpu.{h,cpp}`, `core/gpu_types.h`, `core/gpu_backend.{h,cpp}` | `GPU::{ReadRegister, WriteRegister, DMAWrite, DMARead, CRTCTickEvent, UpdateDisplay}`, `GPUBackend` | GP0/GP1 command FIFO, GPUSTAT, CRTC scanline timing, shadow VRAM, and abstract backend command emission. | `Nitro::PS1::Ps1GpuFrontend` + `Nitro::PS1::IPs1GpuRenderer`. |
| **GPU Hardware Renderer** | `core/gpu_hw.{h,cpp}`, `core/gpu_hw_shadergen.{h,cpp}`, `core/gpu_hw_texture_cache.{h,cpp}` | `GPU_HW`, `GPU_HW::BatchVertex`, `GPU_HW_ShaderGen`, `GPUTextureCache` | Host GPU VRAM texture, dirty-rect tracking, vertex batching, ROV/dual-source blend, dynamic shader generation, upscaling. | `Nitro::PS1::Ps1HwRenderer` targeting `Nitro::Gfx::IDevice` (D3D12/Vulkan). |
| **GPU Software Renderer** | `core/gpu_sw.{h,cpp}`, `core/gpu_sw_rasterizer*.{h,cpp,inl}` | `GPU_SW`, AVX2 rasterizer | Bit-exact CPU 16-bit VRAM rasterizer and display upload path. | `Nitro::PS1::Ps1SwRenderer` (built first as verification oracle). |
| **Video Thread & Host GFX** | `core/video_thread.{h,cpp}`, `util/gpu_device.{h,cpp}`, `util/{d3d12,vulkan,d3d11,opengl,metal}_*.{h,cpp}` | `VideoThread`, `GPUDevice`, `D3D12Device`, `VulkanDevice` | Decoupled host render thread and multi-API graphics device abstraction. | `Nitro::Gfx::RenderThread` + `Nitro::Gfx::D3D12Device` / `VulkanDevice` (Universal). |
| **SPU & Audio** | `core/spu.{h,cpp}`, `util/audio_stream.{h,cpp}`, `util/{cubeb,xaudio2,sdl}_audio_stream.cpp` | `SPU::{GeneratePendingSamples, DMAWrite, DMARead}`, `CoreAudioStream` | 24-voice ADPCM synth, 512 KB RAM, reverb, capture buffers, IRQ9, and host audio streaming. | `Nitro::Audio::OutputStream` (Universal WASAPI/XAudio2/Cubeb) + `Nitro::PS1::SpuUnit`. |
| **CD-ROM & Media** | `core/cdrom.{h,cpp}`, `core/cdrom_async_reader.{h,cpp}`, `util/cd_image*.cpp` | `CDROM::{ReadRegister, WriteRegister, DMARead, GetAudioFrame}`, `CDImage` | 32-command CD-ROM controller, XA-ADPCM/CD-DA audio FIFO, async sector reader, and disc container parsers. | `Nitro::Media::OpticalDiscImage` (Universal CUE/CHD/ISO) + `Nitro::PS1::CdromController`. |
| **MDEC** | `core/mdec.{h,cpp}` | `MDEC::{ReadRegister, WriteRegister, DMAWrite, DMARead}` | Hardware macroblock RLE/IDCT/YUV→RGB FMV decoder. | `Nitro::PS1::MdecUnit`. |
| **Peripherals & BIOS** | `core/pad.{h,cpp}`, `core/sio.{h,cpp}`, `core/pio.{h,cpp}`, `core/controller*.{h,cpp}`, `core/memory_card.{h,cpp}`, `core/bios.{h,cpp}` | `Pad`, `SIO`, `PIO`, `Controller`, `MemoryCard`, `BIOS::{GetBIOSImage, PatchBIOSFastBoot}` | Serial controller/memcard bus, multitap, link cable, expansion port, and user-supplied BIOS verification. | `Nitro::Input::InputBridge` (Universal) + `Nitro::PS1::{PadBus, MemCard, BiosLoader}`. |

---

## 2. Key End-to-End Execution Flows

### Flow A: Guest Instruction Execution → Fastmem Fault → Backpatch
1. `System::Execute()` calls `CPU::CodeCache::Execute()`.
2. Dispatcher indexes `CodeLUTArray[pc >> 16][(pc & 0xFFFF) >> 2]` and jumps to compiled native `Block::host_code`.
3. Native x64 instruction executes `mov eax, [rbx + rcx]` (where `rbx = fastmem_base`, `rcx = guest_vaddr`).
4. If `guest_vaddr` targets MMIO (`0xBF801810`), the 4 GB arena page is `PAGE_NOACCESS` → Windows VEH / POSIX SIGSEGV invokes `PageFaultHandler` → `HandleFastmemException()`.
5. `HandleFastmemException()` finds `LoadstoreBackpatchInfo` by faulting host RIP, emits a slow-path thunk in the far code buffer via `Recompiler::CompileLoadStoreThunk()`, and overwrites the faulting site with a direct `JMP` to the thunk (`BackpatchLoadStore()`).
6. Control resumes at the patched site; the thunk calls `Bus::ReadMemoryWord` → `GPU::ReadRegister(0)` (`GPUREAD`), and future iterations execute with zero OS fault overhead.

### Flow B: GPU Linked-List DMA → Hardware Batch Render → Presentation
1. Game writes GPU DMA Channel 2 `MADR` (ordering table head) and `CHCR` (`SyncMode = 2`, Start = 1) via `Bus` → `DMA::WriteRegister()`.
2. `DMA` walks RAM linked-list headers, pushing command words into `GPU::DMAWrite()` and halting the CPU for Hyper-Page RAM ticks (`DMA::HaltTransfer`).
3. `GPU::ExecuteCommands()` parses `GP0` packets, updates `GPUSTAT`/draw state, optionally queries `CPU::PGXP::GetPreciseVertex()`, and enqueues a `GPUBackendDrawPolygonCommand` to `VideoThread`.
4. `VideoThread` invokes `GPU_HW::DrawPolygon()`, which checks `CheckForTexPageOverlap()`, appends `BatchVertex` entries, and flushes draw calls via `GPUDevice` (`D3D12Device` / `VulkanDevice`) using shaders from `GPU_HW_ShaderGen`.
5. On VBlank (`GPU::CRTCTickEvent`), `InterruptController::SetLineState(IRQ::VBLANK, true)` fires, and `GPU::UpdateDisplay()` submits `GPUBackendUpdateDisplayCommand` to scan out the active VRAM rectangle to the host swapchain.

---

## 3. Architectural Design Patterns Observed

- **Namespace-Scoped Cache-Aligned Singletons:** `ALIGN_TO_CACHE_LINE static <Device>State s_state;` minimizes pointer chasing in inner loops (note: Nitro Console should encapsulate these inside a per-session `Ps1Machine` heap object or context struct so multiple console profiles never collide in memory and cleanly tear down on session exit).
- **Bidirectional State Serialization (`StateWrapper`):** Eliminates save/load schema drift by running one `DoState()` function for both reading and writing.
- **Deferred Lazy Evaluation:** Timers, SPU, and GPU CRTC avoid per-cycle ticking by computing exact future event deadlines and catching up on demand via `InvokeEarly()`.
- **Dual-Mode Oracle Verification:** Pairing a bit-exact software renderer (`GPU_SW`) and interpreter (`CPU::Execute`) alongside high-speed hardware/JIT backends (`GPU_HW`, `CPU::Recompiler`) provides an instant ground-truth oracle for debugging regressions.
