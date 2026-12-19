# 07 — Source Code Analysis & Execution Flow Traces (PCSX2)

**Research Subject:** PCSX2 (`https://github.com/PCSX2/pcsx2.git`, commit `65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b`)  
**Scope:** Verified source paths, classes/structures, execution flows, component dependencies, and clean-room Nitro Console design equivalents.

---

## 1. Subsystem-to-Source Master Map

| Subsystem | Source Files (`pcsx2/` & `common/`) | Key Classes / Functions | Responsibility & Component Relationships | Nitro Console Independent Implementation |
| :--- | :--- | :--- | :--- | :--- |
| **VM Lifecycle** | `pcsx2/VMManager.{h,cpp}`, `pcsx2/ps2/BiosTools.{h,cpp}` | `VMManager::{InitializeAsync, Execute, Reset, Shutdown, SaveState, LoadState}`, `ConfigParam` | Orchestrates BIOS loading, memory allocation, EE/IOP/MTVU/MTGS startup, game DB settings, and save states. | `Nitro::PS2::Ps2Machine` implementing `Nitro::Core::IConsoleCore` (zero global state). |
| **EE CPU (R5900)** | `pcsx2/R5900.{h,cpp}`, `MMI.cpp`, `FPU.cpp`, `COP0.{h,cpp}`, `x86/iR5900*`, `x86/BaseblockEx.{h,cpp}` | `cpuRegisters`, `fpuRegisters`, `CP0regs`, `tlbs`, `iR5900Analysis` | 294.912 MHz MIPS-III/IV + 128-bit MMI + non-IEEE FPU + 48-entry TLB + x64/ARM64 JITs. | `Nitro::PS2::R5900Cpu` + Xbyak x64 JIT using Nitro's universal `CodeCache`. |
| **Vector Units (VU0/1)** | `pcsx2/VU.h`, `VU0*.cpp`, `VU1*.cpp`, `x86/microVU*.{h,cpp,inl}`, `MTVU.{h,cpp}` | `VURegs`, `microProgManager`, `microProgram`, `VU_Thread` | Dual 128-bit VLIW FP processors, microprogram-caching JIT (`microVU`), and 16 MB ring-buffered `MTVU` worker thread. | `Nitro::PS2::VuEngine` (program-caching VLIW JIT) + `Nitro::PS2::MtVuWorker`. |
| **VIF0 / VIF1** | `pcsx2/Vif*.{h,cpp}`, `x86/Vif_Dynarec.cpp`, `x86/Vif_UnpackSSE.{h,cpp}` | `vifStruct`, `VIFregisters`, `Vif1_MFIFO` | Unpacks compressed vertex streams via JITed SSE kernels into VU memory; feeds GIF Path 2 (`DIRECT`). | `Nitro::PS2::VifUnit` with SIMD/JIT unpacker. |
| **GIF & MTGS** | `pcsx2/Gif*.{h,cpp}`, `pcsx2/MTGS.{h,cpp}` | `Gif_Tag`, `Gif_ParsePacket`, `MTGS::{StartThread, WaitGS, PostVsyncStart}` | Arbitrates Paths 1/2/3, parses `GIFtag` (`PACKED`/`REGLIST`/`IMAGE`), streams packets over 8 MB ring buffer to GS thread. | `Nitro::PS2::GifArbiter` + `Nitro::Threading::SpscRingBuffer` (`MtGsQueue`). |
| **Graphics Synthesizer** | `pcsx2/GS/GSState.{h,cpp}`, `GSLocalMemory.{h,cpp}`, `GS/Renderers/HW/GSRendererHW.{h,cpp}`, `GSTextureCache.{h,cpp}`, `GS/Renderers/SW/` | `GSLocalMemory`, `GSSwizzleInfo`, `GSOffset`, `GSRendererHW`, `GSRendererSW`, `GSDevice` | 4 MB swizzled eDRAM model, HW texture cache with shuffle/CLUT/DATE/AFAIL emulation, Multi-ISA SW renderer, D3D12/Vulkan/DX11/GL/Metal backends. | `Nitro::PS2::GsLocalMemory` + `GsSwRenderer` (oracle) + `GsHwRenderer` targeting `Nitro::Gfx::IDevice`. |
| **Memory & vTLB** | `pcsx2/MemoryTypes.h`, `pcsx2/vtlb.{h,cpp}` | `EEVM_MemoryAllocMess`, `VTLBPhysical`, `VTLBVirtual`, `vtlb_BackpatchLoadStore` | Dual physical/virtual page tables (`4 KB` pages), 128 MMIO handler slots, and 4 GB VEH fastmem backpatching. | `Nitro::Memory::SoftwareTlb` + `VirtualMemoryArena` (Universal Framework). |
| **Dual DMAC & SIF** | `pcsx2/Dmac.{h,cpp}`, `IopDma.{h,cpp}`, `Sif*.{h,cpp}` | `tDMA_TAG`, `tDMAC_CTRL`, `sifFifo`, `psxDma2..12` | 10-channel EE DMAC (Chain/CALL/RET/MFIFO/Stall), 13-channel IOP DMAC, and 128-word `SIF0`/`SIF1`/`SIF2` FIFOs. | `Nitro::PS2::EeDmac`, `IopDmac`, `SifBridge`. |
| **IOP & Timers** | `pcsx2/R3000A.{h,cpp}`, `x86/iR3000A.{h,cpp}`, `Counters.{h,cpp}`, `IopCounters.{h,cpp}` | `psxRegisters`, `R3000Acpu`, `Counter`, `EECNT_MODE` | 36.864 MHz R3000A IOP + JIT, 4 EE timers, 6 IOP timers, dual INTCs. | `Nitro::PS2::IopCpu` (clean-room MIPS-I core) + `EeTimers` / `IopTimers`. |
| **SPU2 & IPU** | `pcsx2/SPU2/*.{h,cpp}`, `pcsx2/IPU/*.{h,cpp}` | `spu2Mix`, `tIPU_CMD`, `tIPU_CTRL`, `tIPU_BP` | 48-voice 48 kHz dual-core ADPCM audio + 2 MB RAM; hardware MPEG-1/2 IPU macroblock decoder. | `Nitro::PS2::Spu2Unit` → `Nitro::Audio`; `Nitro::PS2::IpuDecoder`. |
| **CDVD & Peripherals** | `pcsx2/CDVD/*`, `pcsx2/SIO/*`, `pcsx2/USB/*`, `pcsx2/DEV9/*`, `pcsx2/FW.{h,cpp}` | `ThreadedFileReader`, `ChdFileReader`, `Sio0`/`Sio2`, `DEV9` | Async ISO/CHD/CSO optical drive, Mechacon, DualShock 2 / 8 MB MemCards, OHCI USB, ATA HDD + SMAP Ethernet. | `Nitro::Media` (Universal) + `Nitro::PS2::{CdvdUnit, Sio2Bus, OhciUsb, Dev9Adapter}`. |

---

## 2. End-to-End PS2 3D Frame Execution Trace (EE → DMAC → VIF1 → MTVU → GIF → MTGS → D3D12)

1. **EE Geometry Submission:** Game builds a `CHAIN_MODE` DMA list in 32 MB EE RDRAM containing `VIF1` `UNPACK` + `MSCAL` microprogram calls, then starts **EE DMA Channel 1 (`VIF1`)**.
2. **VIF1 & MTVU Offload:** `Vif1_Dma` parses the DMA chain and pushes unpack payloads and `ExecuteVU()` commands into `vu1Thread`'s **16 MB SPSC ring buffer**.
3. **VU1 Microprogram Execution:** On the MTVU thread, `microVU` looks up the hashed `microProgram` for `startPC`, executes the compiled x64 SSE/AVX2 vertex transformation loop over VU1's 16 KB Data Memory, and hits `XGKICK`.
4. **GIF Path 1 → MTGS:** `XGKICK` streams `GIFtag` + vertex/register packets into `MTGS`'s **8 MB ring buffer** (`Command::MTVUGSPacket`).
5. **GS Hardware Rasterization:** On the MTGS thread, `GSState` decodes `GIFtag` writes into Context 0/1 registers (`FRAME`, `ZBUF`, `TEX0`, `TEST`, `ALPHA`), `GSRendererHW` resolves 4 MB eDRAM targets/textures in `GSTextureCache`, compiles/binds the D3D12/Vulkan PSO, and draws into the upscaled host render target.
6. **CRTC Merge & Present:** At `VBlank` (`PostVsyncStart`), `GSDevice::DoMerge()` composites GS Circuits 1 & 2 (`PMODE`), applies deinterlacing (`DoInterlace`), and presents to the swapchain.

---

## 3. Architectural Design Patterns Observed

- **Multi-ISA Runtime Dispatch (`MULTI_ISA_DEF`):** Hot CPU-bound subsystems (`GSLocalMemoryMultiISA`, `GSRendererSW`, `SPU2::spu2Mix`, `IPU_MultiISA`) compile the same C++ translation unit multiple times (SSE4.1, AVX2, AVX-512) and bind optimal function pointers at startup.
- **Sign-Bit Tagged Virtual Page Tables (`vtlb`):** Encoding MMIO handlers using the MSB sign bit of a biased host pointer turns every guest memory access into a single `add` + sign-test branch when fastmem isn't active.
- **SPSC Ring-Buffered Co-Processor Pipelining (`MTVU` & `MTGS`):** Exploits the PS2's mostly unidirectional EE → VU1 → GS dataflow to achieve near-linear 3-core host scaling while falling back to deterministic stalls (`WaitVU`/`WaitGS`) on rare readbacks.
