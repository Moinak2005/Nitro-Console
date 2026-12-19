# 09 — Console-Specific Components (Category 2 & PS1-Specific Category 3)

**Purpose:** Isolate every hardware behavior, register model, and optimization in PlayStation 1 emulation that is **unique to the PS1** and must reside strictly inside Nitro Console's `Nitro.PS1` hardware profile—never leaked into the Universal Emulation Framework or assumed to match other consoles (even other MIPS consoles like PS2 or PSP).

---

## 1. Category 2: Dedicated PlayStation 1 Hardware Implementations

| Component | Why It Cannot Be Genericized | Required PS1-Specific Implementation Details |
| :--- | :--- | :--- |
| **1. MIPS R3000A ISA & Pipeline Quirks** | Unlike PS2 (MIPS-III/IV Emotion Engine, 128-bit MMI, no load delay) or PSP (Allegrex, VFPU, no load delay), PS1 is strict **MIPS-I** with mandatory **load delay slots**, no hardware FPU, no TLB, `LWL`/`LWR`/`SWL`/`SWR` unaligned loads/stores, and a 1 KB Scratchpad + 4 KB direct-mapped I-Cache with `SR.IsC` cache isolation. | Full MIPS-I decoder, COP0 exception/cache-isolation model, load-delay register pipeline (`load_delay_reg`), branch-delay tracking, `0xFFFE0130` `CacheControl`, and R3000A-specific `MULT`/`DIV` stall latencies. |
| **2. Geometry Transformation Engine (COP2 / GTE)** | Unique fixed-point 3D vector/matrix co-processor with 64 registers (32 data + 32 control), custom saturation/overflow `FLAG` bits, `UNR` reciprocal division table, `RTPS`/`RTPT`/`NCLIP`/`AVSZ`/`MVMVA`/`NCDS`/`CDP`/`GPF`/`GPL` commands, and per-command cycle counts. | Dedicated `Ps1GteUnit` matching hardware overflow flags and pipeline completion ticks (`gte_completion_tick`). |
| **3. PS1 Unified 16-Bit VRAM & GP0/GP1 GPU** | Unlike modern or even PS2/PSP GPUs, PS1 has no Z-buffer, no perspective-correct texturing, and no separate texture memory—everything lives in a single 1024×512×16-bit VRAM grid with 4-bit/8-bit CLUTs, 64×256 texture pages, 4 fixed semi-transparency equations, bit-15 mask-bit stenciling, 4×4 ordered dithering, and 24-bit scanout mode. | Dedicated `Ps1GpuFrontend` (GP0/GP1 FIFO, `GPUSTAT`, CRTC dotclock/interlacing), `Ps1SwRenderer` (bit-exact 16-bit integer rasterizer), and `Ps1HwRenderer` (VRAM texture + CLUT/mask/transparency shader synthesizer). |
| **4. PS1 Physical Memory Map & `MEMCTRL` Waitstates** | Fixed 3-bit segment masking (`KUSEG`/`KSEG0`/`KSEG1`/`KSEG2`), 2 MB RAM mirrored across 8 MB, 512 KB BIOS at `0x1FC00000`, Scratchpad only in cached segments, and 9 `MEMCTRL` delay registers dynamically altering bus waitstates. | Dedicated `Ps1Bus` mapping the exact PS1 MMIO ranges (`0x1F801000`–`0x1F801FFF`), BIOS/RAM mirrors, and waitstate lookup tables. |
| **5. PS1 7-Channel DMA Controller** | Exact 7-channel topology (`MDECin`, `MDECout`, `GPU`, `CDROM`, `SPU`, `PIO`, `OTC`), GPU reverse-linked-list Ordering Table walker (`OTC` + `SyncMode=2`), `DPCR`/`DICR` priority/IRQ rules, and DRAM Hyper-Page cycle-stealing formula (`words + ceil(words/16)`). | Dedicated `Ps1DmaController`. |
| **6. PS1 11-Line Interrupt Controller & 3 Root Timers** | Exact `I_STAT`/`I_MASK` acknowledge semantics (write 0 to clear), 3 × 16-bit timers wired directly to GPU Dotclock/HBlank/VBlank gates, 2-tick target-reset hold delay, and Timer 0 late-IRQ compensation. | Dedicated `Ps1InterruptController` and `Ps1TimerUnit`. |
| **7. PS1 24-Voice SPU & Hardware Reverb** | 512 KB SPU RAM, 24 ADPCM voices with 4-point Gaussian interpolation, ADSR envelopes, pitch modulation, noise generator, 22.05 kHz 32-register RAM-backed reverb engine, 4 × 1 KB capture buffers, 32-cycle/halfword DMA pacing, and `IRQ9` address-match trigger. | Dedicated `Ps1SpuUnit` generating 44.1 kHz stereo PCM into Nitro's universal audio ring buffer. |
| **8. PS1 CD-ROM Controller (HC05 MCU)** | Unique 32-command protocol, 4-byte banked register interface (`0x1F801800`–`0x1F801803`), 5-interrupt state machine (`INT1`–`INT5`), XA-ADPCM sector filtering, 1×/2× seek/spin-up mechanics, and SubQ/LibCrypt handling. | Dedicated `Ps1CdromController` consuming sectors from Nitro's universal `OpticalDiscImage`. |
| **9. PS1 MDEC Macroblock Decoder** | Proprietary PlayStation RLE + 64-byte quantization tables + 8×8 IDCT + YUV→RGB (`4/8/15/24-bit`) FMV hardware pipeline coupled to DMA0/DMA1 at 448 ticks/block. | Dedicated `Ps1MdecUnit`. |
| **10. PS1 PAD (SIO0), SIO1, PIO & Memory Cards** | Proprietary Sony serial packet protocol for Digital/DualShock/NeGcon/GunCon/Mouse/Multitap and 128 KB Sony Memory Cards, plus BIOS A0/B0/C0 boot/fastboot/PS-EXE injection hooks. | Dedicated `Ps1PadBus`, `Ps1Controller` subclasses, `Ps1MemoryCard`, `Ps1SioLink`, and `Ps1BiosLoader`. |

---

## 2. Category 3 (Console-Specific): PS1-Only Optimizations

- **R3000A Branch-Delay Slot Swapping:** Reordering safe delay-slot instructions ahead of branch evaluation is specific to delay-slot RISC ISAs (MIPS/SH-4; not applicable to x86, PowerPC, or ARM64).
- **Load-Delay Slot Register Tracking in JIT:** Specific to MIPS-I (PS1 only; even PS2/PSP hardware interlocks loads without exposing a 1-instruction load delay).
- **PGXP (Parallel/Precision Geometry Transform Pipeline):** Exclusively solves the PS1's 16-bit integer GTE screen-coordinate truncation and lack of perspective-correct texturing; unnecessary on PS2/PSP/GC/Xbox/Switch which have native floating-point vertex pipelines.
- **PS1 VRAM Self-Sampling & ROV/Dual-Source Transparency Batching:** Tailored specifically to PS1's unified 1024×512×16-bit VRAM and bit-15 semi-transparency/mask-bit semantics.
- **VWait Idle Loop Detection (`BlockFlags::IsVWaitIdleLoop`):** Detecting tight PS1 BIOS/game polling loops waiting for VBlank/interrupts to fast-forward ticks to the next `TimingEvent` without burning host CPU cycles.
