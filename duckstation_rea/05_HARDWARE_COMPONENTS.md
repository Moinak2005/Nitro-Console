# 05 — Hardware Devices, Peripherals & Boot/Firmware Architecture

**Research Subject:** DuckStation (`src/core/{interrupt_controller,timers,spu,cdrom,mdec,pad,sio,pio,controller,memory_card,bios}*.{h,cpp}`)  
**Target Console:** Sony PlayStation 1

---

## 1. Interrupt Controller (`src/core/interrupt_controller.{h,cpp}`)

Mapped at `0x1F801070`–`0x1F80107F`, coordinating **11 edge-triggered IRQ lines** (`InterruptController::NUM_IRQS = 11`):

| Bit | Enum (`InterruptController::IRQ`) | Hardware Source |
| :--- | :--- | :--- |
| 0 | `VBLANK` | GPU CRTC Vertical Blank |
| 1 | `GPU` | GPU `GP0(1Fh)` interrupt request |
| 2 | `CDROM` | CD-ROM controller (INT1–INT5) |
| 3 | `DMA` | DMA controller (`DICR` master IRQ) |
| 4 | `TMR0` | Hardware Timer 0 (Dotclock / Sysclk) |
| 5 | `TMR1` | Hardware Timer 1 (HBlank / Sysclk) |
| 6 | `TMR2` | Hardware Timer 2 (Sysclk / Sysclk÷8) |
| 7 | `PAD` | Controller & Memory Card byte-received (`SIO0`) |
| 8 | `SIO` | Serial Link interface (`SIO1`) |
| 9 | `SPU` | SPU RAM address match (`IRQ9`) |
| 10 | `IRQ10` | Lightpen / Controller / PIO external interrupt |

- **Registers:** `I_STAT` (`+0x0`, write 0-bit to acknowledge/clear, 1-bit leaves unchanged) and `I_MASK` (`+0x4`, read/write bitmask).
- **CPU Interaction:** `UpdateCPUInterruptRequest()` computes `(I_STAT & I_MASK) != 0` and drives `CPU::SetIRQRequest(state)`, setting or clearing COP0 `CAUSE.IP2` (bit 10).

---

## 2. Hardware Timers (`src/core/timers.{h,cpp}`)

Three 16-bit root counters (`NUM_TIMERS = 3`, overflow at `0x10000`) mapped at `0x1F801100`–`0x1F80112F` (each with Current Counter, CounterMode, and Target Value):
- **Clock Sources:**
  - **Timer 0:** Sysclk (33.8688 MHz) or GPU Dotclock; Gate = HBlank (`SetGate(0, hblank)`).
  - **Timer 1:** Sysclk or GPU HBlank; Gate = VBlank (`SetGate(1, vblank)`).
  - **Timer 2:** Sysclk or Sysclk ÷ 8 (`sysclk_div_8_carry` preserves fractional ticks); Gate = Pause/FreeRun.
- **Sync Modes (`SyncMode`):** `PauseWhileGateActive` (0), `ResetOnGateEnd` (1), `ResetAndRunOnGateStart` (2), `FreeRunOnGateEnd` (3).
- **Hardware Quirks Modeled:**
  - `TARGET_RESET_DELAY = 2` ticks: on Sysclk, the counter reads as `target` on the match tick, then holds at `0` for 2 ticks.
  - `CompensateForLateIRQ(TickCount ticks_late)`: holds Timer 0 up to 255 ticks when an IRQ fires slightly late due to JIT block granularity so games reading Timer 0 inside an HBlank ISR observe the expected position.
- **Event Scheduling:** Rather than ticking every cycle, `Timers` predicts `GetTicksUntilNextInterrupt()` and schedules a single `TimingEvent` (`sysclk_event`), synchronizing lazily on register reads (`UpdateForRead` / `SynchronizeGPUForRead`).

---

## 3. Sound Processing Unit — SPU (`src/core/spu.{h,cpp}`)

Mapped at `0x1F801C00`–`0x1F801FFF`, operating at **44,100 Hz** (`SPU::SAMPLE_RATE = 44100`, exactly `SYSCLK_TICKS_PER_SPU_TICK = 768` (`0x300`) master clock cycles per stereo sample):
- **Voice Engine:** **24 independent ADPCM voices** (`NUM_VOICES = 24`), each with 8 control/status registers (Left/Right volume with sweep, Pitch, Start/Loop/Current Address shifted by `VOICE_ADDRESS_SHIFT = 3`, ADSR envelope generator, and 28-sample ADPCM block decoding with 4-point Gaussian interpolation and pitch modulation/noise).
- **SPU RAM:** **512 KB** (`RAM_SIZE = 512 * 1024`), accessed via a 32-halfword FIFO (`FIFO_SIZE_IN_HALFWORDS = 32`) in `ManualWrite`, `DMAWrite`, or `DMARead` mode at `TRANSFER_TICKS_PER_HALFWORD = 32` cycles/halfword (note: source comment documents *Disney's Hercules* lip-sync depending on this exact transfer pacing).
- **Hardware Reverb & Mixing:** 32 reverb registers (`NUM_REVERB_REGS = 32`) implementing a 22.05 kHz multi-tap FIR/comb/all-pass delay line directly inside SPU RAM, mixed with CD-ROM audio (`CDROM::GetAudioFrame`) and external audio.
- **Capture Buffers & IRQ9:** Writes dry Voice 1, Voice 3, and CD-L/R streams into four 1 KB capture buffers (`CAPTURE_BUFFER_SIZE_PER_CHANNEL = 0x400`) in SPU RAM. Any voice, reverb, capture, or DMA access hitting the `IRQ_ADDR` register raises `IRQ::SPU` (`IRQ9`) when `SPUCNT.irq9_enable` is set—DuckStation even predicts upcoming `IRQ9` frames to wake the event scheduler accurately.
- **Host Audio Output:** Streams mixed PCM into `CoreAudioStream` (`util/audio_stream.h`, backed by Cubeb, XAudio2, or SDL) with optional time-stretching (SoundTouch) and Dolby Pro Logic matrix decoding (`audio_matrix_decoder.{h,cpp}`).

---

## 4. CD-ROM Controller & Optical Drive (`src/core/cdrom.{h,cpp}`, `cdrom_async_reader.{h,cpp}`)

Mapped at `0x1F801800`–`0x1F801803` (4 banked 8-bit ports indexed by status bits 0–1):
- **Command & Interrupt State Machine:** Implements all **32 commands** (`Sync` `0x00` through `VideoCD` `0x1F`), a 16-byte Parameter FIFO, 16-byte Response FIFO, 8 sector buffers (`NUM_SECTOR_BUFFERS = 8`), and **5 CD-ROM interrupts** (`INT1 DataReady`, `INT2 Complete`, `INT3 ACK`, `INT4 DataEnd`, `INT5 Error`) feeding `InterruptController::IRQ::CDROM`.
- **Realistic Mechanics & Timing:** Models 1× (`75 sectors/sec`) and 2× (`150 sectors/sec`) read speeds, seek latency (`MIN_SEEK_TICKS = 30000`), spin-up (`INIT_FROM_STOPPED_TICKS = 62000000`, ~1.83 s), and lid-open/disc-swap states.
- **Audio & Media Pipelines:**
  - Decodes **XA-ADPCM** (real-time interleaved speech/music with file/channel filtering via `Setfilter`) and **CD-DA** audio into a 64K-sample ring buffer (`AUDIO_FIFO_SIZE = 65536`) consumed by the SPU.
  - **Asynchronous Readahead (`CDROMAsyncReader`):** Prefetches sectors from disk on a background worker thread so host I/O stalls never hitch the emulation loop.
  - **Disc Image Abstraction (`util/cd_image*.cpp`):** Supports CUE/BIN, CHD (`libchdr`), CCD, MDS, PBP, M3U multi-disc playlists, PPF patches, and LibCrypt SubQ replacement (`cdrom_subq_replacement.{h,cpp}`).

---

## 5. Motion Decoder — MDEC (`src/core/mdec.{h,cpp}`)

Mapped at `0x1F801820`–`0x1F801827` (Command/Data port + Status/Control port):
- Hardware FMV accelerator decoding PlayStation STR/BS streams via 3 commands: `DecodeMacroblock` (1), `SetIqTab` (2 — 64-byte luma/chroma quantization tables), and `SetScale` (3 — 64-entry IDCT scale table).
- Consumes RLE-compressed 16-bit halfwords over **DMA0 (`MDECin`)** into a 1024-word input FIFO, performs inverse zigzag, dequantization, 8×8 2D IDCT across 6 blocks (`Cr`, `Cb`, `Y0`–`Y3`) at `TICKS_PER_BLOCK = 448` cycles, converts YUV→RGB (`4-bit`, `8-bit`, `15-bit`, or `24-bit` output depth), and emits 16×16 pixel macroblocks over **DMA1 (`MDECout`)**.

---

## 6. Peripherals: PAD, SIO, PIO, Controllers & Memory Cards

- **PAD / SIO0 (`src/core/pad.{h,cpp}`):** Synchronous serial interface at `0x1F801040` (`JOY_DATA`, `JOY_STAT`, `JOY_MODE`, `JOY_CTRL`, `JOY_BAUD`) driving 2 physical ports (expandable to 8 slots via 2 multitaps) shared between **Controllers** (`0x01` select) and **Memory Cards** (`0x81` select).
  - **Controller Implementations:** Polymorphic `Controller` base class (`controller.{h,cpp}`) with dedicated classes for `DigitalController`, `AnalogController` (DualShock + rumble), `AnalogJoystick`, `NeGcon`, `NeGconRumble`, `GunCon`, `Justifier`, `PlayStationMouse`, `JogCon`, and `DDGOController`.
  - **Memory Cards (`memory_card.{h,cpp}`, `memory_card_image.{h,cpp}`):** Emulate standard 128 KB (1024 × 128-byte sectors) Sony memory cards with sector read/write checksums, flag bytes, and deferred host file flushing.
- **SIO / SIO1 (`src/core/sio.{h,cpp}`):** Asynchronous UART serial link port at `0x1F801050` for PS1 Link Cable multiplayer (bridgable over host TCP/UDP sockets).
- **PIO / EXP1 (`src/core/pio.{h,cpp}`):** Pluggable expansion interface at `0x1F000000` (e.g., cheat cartridges, `pcdrv` host filesystem bridge in `pcdrv.{h,cpp}`).

---

## 7. Boot & Firmware (BIOS) Architecture (`src/core/bios.{h,cpp}`)

DuckStation **does not ship or embed proprietary Sony BIOS binaries**. Instead, it implements a clean, legitimate user-supplied firmware interface:
1. **Discovery & Identification:** `BIOS::FindBIOSImagesInDirectory()` scans a user-configured BIOS directory for 512 KB images, hashes them (`BIOS::ImageInfo::Hash`), and matches against known retail/debug/PSone BIOS metadata (`GetInfoForHash`) to verify region compatibility (`NTSC-J`, `NTSC-U`, `PAL`).
2. **Cold Boot Sequence:** Maps the 512 KB BIOS ROM at `0x1FC00000` (mirrored to `0xBFC00000` in `KSEG1`), sets CPU PC to `0xBFC00000`, and executes the BIOS hardware initialization (clearing RAM, setting `MEMCTRL`, installing Kernel A0/B0/C0 syscall vectors in low RAM, initializing CD-ROM/GPU/SPU, and loading `SYSTEM.CNF` → `BOOT = cdrom:\...`).
3. **Optional Fast Boot (`PatchBIOSFastBoot`):** Applies an in-memory instruction patch to the BIOS image's shell branch (per known BIOS variant `FastBootPatch`) to bypass the Sony/PlayStation intro animation and jump directly to disc boot.
4. **Direct Executable / PSF Loading:** Supports booting standalone homebrew/test `.exe` (`PSEXEHeader` validation + `Bus::InjectExecutable`) and `.psf` audio rips (`psf_loader.{h,cpp}`) by letting the BIOS finish kernel setup and then injecting the executable at the shell entry breakpoint.
