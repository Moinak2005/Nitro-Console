# 05 — Hardware Devices, Peripherals & Boot/Firmware Architecture

**Research Subject:** PCSX2 (`pcsx2/{Counters,IopCounters,Dmac,IopIrq,SPU2,IPU,CDVD,SIO,USB,FW,DEV9,ps2/BiosTools}*`)  
**Target Console:** Sony PlayStation 2

---

## 1. Dual Interrupt Controllers (EE INTC & IOP INTC)

- **EE INTC (`pcsx2/Dmac.h:204-221`, `Hw.cpp`):** 15 IRQ lines (`INTC_GS`, `INTC_SBUS`, `INTC_VBLANK_S`, `INTC_VBLANK_E`, `INTC_VIF0`, `INTC_VIF1`, `INTC_VU0`, `INTC_VU1`, `INTC_IPU`, `INTC_TIM0`–`INTC_TIM3`, `INTC_SFIFO`, `INTVU0_WD`) feeding EE COP0 `IP2` (`INT0`), while EE DMAC interrupts (`DMAInter`) feed COP0 `IP3` (`INT1`). `INTC_STAT` is cleared by writing `1` bits; `INTC_MASK` is **toggled** (XORed) by writing `1` bits—a classic PS2 hardware quirk.
- **IOP INTC (`pcsx2/IopIrq.cpp`, `IopHw.h`):** Extends PS1's `I_STAT` (`0x1F801070`) / `I_MASK` (`0x1F801074`) with `I_CTRL` (`0x1F801078`, master interrupt enable) and additional PS2 sources (`CDVD`, `SPU2`, `USB`, `DEV9`, `FireWire`, `SIO2`, `Timers 3–5`).

---

## 2. Dual Timer Subsystems (EE Timers & IOP Timers)

- **4 × 16-bit EE Timers (`pcsx2/Counters.{h,cpp}`):** Clocked by `BUSCLK` (147.456 MHz), `BUSCLK/16`, `BUSCLK/256`, or external `HBlank`, with configurable HBlank/VBlank gates (`GateMode` 0–3). Hardware quirk verified in `Counters.h:31`: *ZeroReturn only resets the counter if `TargetInterrupt` is enabled*.
- **6 IOP Timers (`pcsx2/IopCounters.{h,cpp}`):** Timers 0–2 are 16-bit (PS1-compatible); Timers 3–5 are 32-bit, clocked by `IOPCLK` (36.864 MHz), `IOPCLK/8`, `IOPCLK/16`, `IOPCLK/256`, or `HBlank`/`PixelClock`.

---

## 3. Sound Processing Unit 2 — SPU2 (`pcsx2/SPU2/*.{h,cpp}`)

Mapped on the IOP bus (`0x1F900000`, with PS1 compat window `0x1F801C00`), running natively at **48,000 Hz** (`SPU2::SAMPLE_RATE = 48000`, or `44,100 Hz` in PSX mode):
- **Dual Core Architecture:** Two complete 24-voice ADPCM cores (**48 total voices**), each with its own ADSR envelope (`ADSR.cpp`), 4-point Gaussian interpolation (`interpolate_table.h`), noise/pitch modulation, independent hardware reverb processor (`Reverb.cpp`, `ReverbResample.cpp`), and independent DMA channel (Core 0 → IOP DMA4, Core 1 → IOP DMA7).
- **2 MB SPU2 RAM:** Shared between both cores (4× the PS1's 512 KB), with `ADMA` (AutoDMA) streaming for continuous stereo PCM playback (e.g., FMVs and streamed music) and Multi-ISA SIMD mixing (`MULTI_ISA_DEF(void spu2Mix())`).

---

## 4. Image Processing Unit — IPU (`pcsx2/IPU/*.{h,cpp}`)

Mapped on EE MMIO (`0x10002000`–`0x1000203F`) and fed via EE DMA3 (`fromIPU`) / DMA4 (`toIPU`):
- Hardware **MPEG-1 / MPEG-2** video bitstream decoder (`mpeg2_vlc.h`, `IPU_MultiISA.cpp`, `yuv2rgb.cpp`, `IPUdither.cpp`) with an 8-quadword input FIFO (`IFC`), 8-quadword output FIFO (`OFC`), and 2-quadword internal bit-buffer (`tIPU_BP`).
- Executes commands `BCLR`, `IDEC` (Intra Decode), `BDEC` (Block Decode), `VDEC` (Variable Length Decode), `FDEC`, `SETIQ`, `SETVQ`, `CSC` (Color Space Convert YCbCr→RGB32/RGB16), `PACK`, and `SETTH`.

---

## 5. CDVD Optical Drive & Mechacon (`pcsx2/CDVD/*.{h,cpp}`)

- Emulates both CD-ROM (700 MB) and single/dual-layer DVD-ROM (4.7 GB / 8.5 GB) mechanics, N-commands (async disc read/seek/CD-DA) and S-commands (sync RTC, NVRAM, Mechacon version, disc type, regional auth).
- **Container Abstraction (`ThreadedFileReader`):** Supports ISO, BIN/CUE, **CHD** (`ChdFileReader`), **CSO/ZSO** (`CsoFileReader`), Gzipped ISO (`GzippedFileReader`), and physical disc reading on a background I/O thread.

---

## 6. Peripherals: SIO2, USB, FireWire & DEV9

- **SIO2 (`pcsx2/SIO/`):** Upgraded high-speed DMA-driven serial bus (IOP DMA11/12) supporting **DualShock 2** (pressure-sensitive analog buttons), **8 MB PS2 Memory Cards** (MagicGate-authenticated NAND flash), PS1 controllers/memcards, and 2 × 4-port Multitaps.
- **USB (`pcsx2/USB/`):** Emulates the PS2's **OHCI USB 1.1 controller** (`0x1F801600`, adapted from `qemu-usb`), supporting EyeToy camera, USB microphones (SingStar), lightguns (GunCon 2), steering wheels/HID pads, mass storage (`usb-msd`), and printers.
- **DEV9 (`pcsx2/DEV9/`):** Expansion Bay interface emulating the **ATA Hard Disk Drive** (`ATA/`, used by FFXI and HDD-install games) and **SMAP Ethernet Adapter** (`smap.{h,cpp}`, `pcap_io`, `sockets`, `InternalServers` for DNS/DHCP/LAN play).
- **FireWire / i.LINK (`pcsx2/FW.{h,cpp}`):** IEEE 1394 controller at `0x1F808400` (register stubbing/LAN support).

---

## 7. Boot & Firmware Architecture (`pcsx2/ps2/BiosTools.{h,cpp}`, `pcsx2/Elfheader.{h,cpp}`)

PCSX2 **does not ship or redistribute proprietary Sony PS2 BIOS ROMs**:
- Requires a legitimate user-supplied **4 MB PS2 BIOS dump** (`ROM`, plus optional `ROM1`/`ROM2` and `NVM` files).
- **Cold Boot:** EE starts at `0xBFC00000` (4 MB Boot ROM), initializes RDRAM/TLB/IOP/SIF, loads IOP kernel (`IOPBOOT`) from ROM0, runs the PS2 OSDSYS menu, authenticates disc media via CDVD, and executes `SYSTEM.CNF` → `BOOT2 = cdrom0:\...` ELF.
- **Fast Boot:** Patches/HLEs `ConfigParam` OSD syscalls (`BiosTools.h:25-55`) and boots directly into the game's ELF executable (`Elfheader.{h,cpp}`) after kernel initialization.
