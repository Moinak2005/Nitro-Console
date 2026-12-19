# 01 — System Architecture Overview (DuckStation / PlayStation 1)

**Research Subject:** DuckStation (`https://github.com/stenzek/duckstation.git`)  
**Analyzed Commit:** `db9e9802afde5bc69f81d604e4974e4b25055d81`  
**Target Console:** Sony PlayStation 1 (PSX / PSone)  
**Target Framework:** Nitro Console Universal Emulation System

---

## 1. Executive Architectural Summary

DuckStation is a cycle-conscious, single-threaded emulation core with an optionally decoupled host presentation/GPU thread (`VideoThread`) and asynchronous optical disc I/O (`CDROMAsyncReader`). Its architecture faithfully models the PlayStation 1 as a tightly coupled, master-clock-driven SoC where a **33.8688 MHz** (`44100 * 0x300`) MIPS R3000A CPU shares a 32-bit system bus with a 7-channel DMA controller, a 2D/3D rasterization GPU with 1 MB (optionally 2 MB) VRAM, a 24-voice ADPCM Sound Processing Unit (SPU) with 512 KB RAM, a Macroblock Decoder (MDEC), a CD-ROM subsystem, three hardware timers, an 11-line Interrupt Controller, and serial/parallel peripheral interfaces (PAD, SIO, PIO).

Rather than building a monolithic emulator class, DuckStation organizes each hardware component as a dedicated C++ namespace (`System`, `CPU`, `Bus`, `DMA`, `GPU`, `SPU`, `CDROM`, `MDEC`, `Timers`, `InterruptController`, `Pad`, `SIO`, `PIO`, `GTE`, `BIOS`) with explicit lifecycle hooks (`Initialize`, `Reset`, `Shutdown`, `DoState`) and global cache-aligned state structs for minimal indirection overhead in the hot execution loop.

---

## 2. Original PlayStation 1 Hardware Model

| Hardware Subsystem | Original PS1 Specification | DuckStation Implementation (`src/core/`) |
| :--- | :--- | :--- |
| **Master Clock** | 33.8688 MHz (`44100 * 768` Hz) | `System::MASTER_CLOCK = 44100 * 0x300` (`system.h`) |
| **CPU** | LSI Logic CW33300 (MIPS R3000A, 32-bit RISC, MIPS-I ISA) | `cpu_core.{h,cpp}`, `cpu_code_cache.{h,cpp}`, `cpu_recompiler*.{h,cpp}` |
| **Co-Processors** | COP0 (System Control, no TLB), COP2 (GTE — Geometry Transformation Engine) | `cpu_types.h` (`Cop0Registers`), `gte.{h,cpp}`, `gte_types.h` |
| **On-Chip Memory** | 4 KB Instruction Cache (16-byte lines), 1 KB Scratchpad (D-Cache repurposed) | `CPU::State::icache_tags/icache_data`, `CPU::State::scratchpad` (`cpu_core.h`) |
| **Main RAM** | 2 MB EDO DRAM (`0x00000000`–`0x001FFFFF`, mirrored to 8 MB) | `Bus::Globals::ram` (`bus.h`, configurable up to 16 MB `RAM_MAX_SIZE`) |
| **BIOS ROM** | 512 KB ROM (`0x1FC00000`–`0x1FC7FFFF`) | `Bus::Globals::bios`, `bios.{h,cpp}` |
| **GPU** | Sony CXD8514Q / CXD8561Q, 1 MB 16-bit VRAM (1024×512), GP0/GP1 command ports | `gpu.{h,cpp}`, `gpu_hw.{h,cpp}`, `gpu_sw.{h,cpp}`, `gpu_backend.{h,cpp}` |
| **DMA Controller** | 7 channels (MDECin, MDECout, GPU, CDROM, SPU, PIO, OTC) | `dma.{h,cpp}` |
| **Interrupt Controller** | 11 IRQ lines (`I_STAT`, `I_MASK`) feeding CPU COP0 `IP2` | `interrupt_controller.{h,cpp}` |
| **Timers** | 3 × 16-bit counters (Dotclock/Sysclk, HBlank/Sysclk, Sysclk/Sysclk÷8) | `timers.{h,cpp}` |
| **SPU** | 24-voice ADPCM + hardware reverb, 44.1 kHz stereo, 512 KB SPU RAM | `spu.{h,cpp}` |
| **CD-ROM** | 1x/2x drive, 32 commands, XA-ADPCM & CD-DA audio, SubQ subchannels | `cdrom.{h,cpp}`, `cdrom_async_reader.{h,cpp}`, `util/cd_image*.cpp` |
| **MDEC** | Motion JPEG-like macroblock decoder (RLE, IDCT, YUV→RGB) | `mdec.{h,cpp}` |
| **Peripherals** | 2 controller / memory card slots (PAD), Serial Link (SIO), Expansion (PIO) | `pad.{h,cpp}`, `sio.{h,cpp}`, `pio.{h,cpp}`, `controller.{h,cpp}`, `memory_card.{h,cpp}` |

---

## 3. System Orchestration & Lifecycle (`src/core/system.{h,cpp}`)

DuckStation models the console's runtime state machine via `System::State` (`src/core/system.h`):
`Shutdown -> Starting -> Running <-> Paused -> Resetting / Stopping -> Shutdown`.

### 3.1 Boot & Initialization Sequence (`System::BootSystem` / `System::Initialize`)
1. **Media & Region Detection:** Determines boot mode (`FullBoot`, `FastBoot`, `BootEXE`, `BootPSF`, `ReplayGPUDump`) and disc/console region (`NTSC-J`, `NTSC-U`, `PAL`) using `System::GetRegionForImage`, `System::GetGameDetailsFromImage`, and the game compatibility database (`game_database.{h,cpp}`).
2. **Firmware (BIOS) Loading:** Calls `BIOS::GetBIOSImage()` (`src/core/bios.h`) to locate and hash-verify a legitimate user-supplied 512 KB BIOS image matching the console region. If missing, returns `System::BootResult::MissingBIOS`.
3. **Memory & Core Initialization:** Allocates the virtual memory map and fastmem arena (`Bus::AllocateMemory`), initializes `TimingEvents`, `CPU`, `CPU::CodeCache`, `Bus`, `DMA`, `InterruptController`, `Timers`, `GPU`, `SPU`, `CDROM`, `MDEC`, `Pad`, `SIO`, `PIO`, and `GTE`.
4. **Video Backend Creation:** Spawns or configures the `GPUBackend` (`GPU_HW` or `GPU_SW`) via `VideoThread::CreateGPUBackend()` (`src/core/video_thread.h`), binding it to a host `GPUDevice` (D3D11, D3D12, Vulkan, OpenGL, or Metal).
5. **Fast Boot / Executable Injection (Optional):**
   - **Full Boot:** CPU starts at `CPU::RESET_VECTOR` (`0xBFC00000`), executing the BIOS cold-boot sequence, shell, license check, and `SYSTEM.CNF` boot.
   - **Fast Boot:** `BIOS::PatchBIOSFastBoot()` patches the BIOS shell jump in RAM/ROM image so it skips the intro logo and jumps straight to disc executable loading.
   - **Direct PS-EXE Injection:** `Bus::InjectExecutable()` loads a PS-EXE binary directly into RAM after BIOS kernel initialization reaches the shell entry point.

### 3.2 Main Emulation Loop (`System::Execute`)
- Runs on the dedicated CPU/emulation thread.
- Dispatches either `CPU::Execute()` (interpreter) or `CPU::CodeCache::Execute()` (recompiler).
- Execution advances until `CPU::g_state.pending_ticks >= CPU::g_state.downcount`, at which point `TimingEvents::RunEvents()` fires all due hardware events (GPU CRTC scanlines/VBlank, Timers, SPU sample generation, CD-ROM sector/command callbacks, DMA unhalt, PAD/SIO transfers).
- At VBlank, `GPU::UpdateDisplay()` submits the frame to `VideoThread`, `SPU::GeneratePendingSamples()` flushes audio to `CoreAudioStream`, and `System::Throttle()` paces host wall-clock time to the guest refresh rate (~59.94 Hz NTSC / ~50.00 Hz PAL).

---

## 4. Save-State & Compatibility Architecture

- **Unified Serialization (`StateWrapper`):** Every subsystem implements `DoState(StateWrapper& sw)` (`src/util/state_wrapper.{h,cpp}`), using bidirectional serialization (read/write via the same code path) with version gating (`save_state_version.h`). Separate `DoMemoryState()` paths support low-overhead in-memory snapshots for runahead and rewind.
- **Taint Tracking (`System::Taint`):** Explicitly flags non-standard execution conditions (`CPUOverclock`, `CDROMReadSpeedup`, `CDROMSeekSpeedup`, `ForceFrameTimings`, `ExpandedRAM`, `ExpandedVRAM`, `Cheats`, `Patches`, `MemoryCardMismatch`) to assist debugging and achievement integrity.
- **Per-Game Compatibility Database (`game_database.{h,cpp}`):** Applies hardware workarounds (e.g., disabling fastmem, forcing interpreter/cache, adjusting DMA/CDROM/PGXP traits) keyed by game serial without hardcoding hacks into core hardware logic.

---

## 5. Key Architectural Takeaways for Nitro Console

1. **Deterministic Single-Clock Core:** Keeping CPU, Bus, DMA, Timers, Interrupts, CD-ROM, MDEC, and GPU command parsing on one deterministic emulation thread eliminates race conditions and guarantees accurate PS1 timing.
2. **Decoupled Host Presentation:** Separating the emulated GPU state machine (`GPU`) from the host rendering backend (`GPUBackend` + `GPUDevice` on `VideoThread`) allows Nitro Console to share a single DirectX 12 / Vulkan host renderer across all consoles while keeping PS1 VRAM/GP0 semantics strictly isolated.
3. **Clean Subsystem Lifecycle:** Requiring every console profile in Nitro Console to expose uniform `Initialize / Reset / RunFrame / Shutdown / SerializeState` interfaces lets Nitro Console's existing UI instantiate *only* the PlayStation 1 core during a PS1 session.
