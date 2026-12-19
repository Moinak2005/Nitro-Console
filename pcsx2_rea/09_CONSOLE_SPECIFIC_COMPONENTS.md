# 09 — Console-Specific Components (PlayStation 2 — Category 2 & PS2-Specific Category 3)

**Purpose:** Isolate every hardware behavior, register set, memory layout, and optimization that is **unique to the PlayStation 2** and must reside strictly inside Nitro Console's `Nitro.PS2` hardware profile.

---

## 1. Category 2: Dedicated PlayStation 2 Hardware Implementations

| Component | Why It Must Be PS2-Specific | Required Implementation Details (`Nitro.PS2`) |
| :--- | :--- | :--- |
| **1. Emotion Engine (MIPS R5900) ISA & Non-IEEE FPU** | Unique MIPS-III/IV hybrid with 128-bit MMI instructions, dual `HI0/LO0`/`HI1/LO1`, `sa` funnel shift, 48-entry TLB with Scratchpad `S` bit, and a **non-IEEE-754 COP1 FPU** (no NaN/Inf, clamp to `±FLT_MAX`, flush-to-zero, truncate-to-zero, 32-bit `ACC`). | Dedicated `Ps2R5900Cpu` decoder, interpreter, x64 JIT, COP0 TLB/exception engine, and clamped FPU pipeline. |
| **2. Dual VLIW Vector Units (VU0 & VU1)** | Custom 64-bit VLIW (Upper FMAC + Lower FDIV/EFU/IALU) 4-wide FP co-processors with 4-cycle FMAC flag pipelines (`MAC`/`STATUS`/`CLIP`), `Q`/`P` dividers, VU0 Macro/Micro dual-mode, and VU1 `XGKICK`→GIF Path 1. | Dedicated `Ps2VuUnit` (interpreter + `MicroVuJit` program cache) and optional `MtVuWorker` thread. |
| **3. VIF0, VIF1 & GIF Pipeline** | Proprietary PS2 vertex decompression commands (`UNPACK`, `STCYCL`, `STMOD`, `STMASK`, `STROW`/`STCOL`, `MSCAL`, `DIRECT`, `MFIFO`) and 3-path `GIFtag` (`PACKED`/`REGLIST`/`IMAGE`) arbiter. | Dedicated `Ps2VifUnit`, `VifUnpackJit`, and `Ps2GifArbiter`. |
| **4. Graphics Synthesizer (GS) & 4 MB Swizzled eDRAM** | Completely unique page/block/column eDRAM swizzling across 10+ pixel/Z formats (`PSMCT32/24/16`, `PSMT8/4`, `PSMZ32/24/16`), dual drawing contexts, `DATE`, `AFAIL` partial writes, `0..255` alpha scaling, and 2-circuit CRTC `PMODE` merging. | Dedicated `Ps2GsLocalMemory` swizzle engine, `Ps2GsSwRenderer` (Multi-ISA oracle), and `Ps2GsHwRenderer` (`GsTextureCache` + shader generator). |
| **5. 10-Channel EE DMAC, 13-Channel IOP DMAC & SIF** | Unique 128-bit EE DMA `tDMA_TAG` chain engine (`REFE`/`CNT`/`NEXT`/`REF`/`REFS`/`CALL`/`RET`/`END` + `ASR0/1` stack + MFIFO + Stall Control), IOP 13-channel DMAC, and `SIF0/1/2` 128-word FIFOs (including sub-QWC junk-data padding quirk). | Dedicated `Ps2EeDmac`, `Ps2IopDmac`, and `Ps2SifBridge`. |
| **6. IOP R3000A (36.864 MHz) & PS2 IOP MMIO** | Shares MIPS-I ISA with PS1, but runs at 36.864 MHz with PS2-specific IOP registers (`I_CTRL`, 6 timers including 32-bit T3–T5, `SSBUS`, `SIO2`, `CDVD`, `SPU2`, `USB`, `DEV9`, `FW`). | Dedicated `Ps2IopSubsystem` (reusing clean-room MIPS-I decoder concepts without coupling to `Nitro.PS1`). |
| **7. SPU2 (48-Voice Dual-Core Audio)** | Dual 24-voice ADPCM cores @ 48 kHz (44.1 kHz PSX mode), 2 MB RAM, dual hardware reverb engines, and `ADMA` streaming on IOP DMA4/7. | Dedicated `Ps2Spu2Unit`. |
| **8. IPU (Hardware MPEG-1/2 Decoder)** | Proprietary PS2 register/FIFO interface (`IDEC`/`BDEC`/`VDEC`/`CSC`) over EE DMA3/4. | Dedicated `Ps2IpuDecoder`. |
| **9. CDVD, Mechacon, SIO2, DEV9, USB & PS2 BIOS** | CD/DVD Mechacon N/S-commands, NVRAM/RTC, DualShock 2 pressure-sensitive packets, 8 MB MagicGate memory cards, SMAP Ethernet + ATA HDD, and 4 MB PS2 BIOS (`ROM`/`ROM1`/`ROM2`) boot/fast-boot HLE. | Dedicated `Ps2Cdvd`, `Ps2Sio2`, `Ps2Dev9`, `Ps2OhciUsb`, and `Ps2BiosLoader`. |

---

## 2. Category 3 (Console-Specific): PS2-Only Optimizations

- **VU1 `MTVU` Asynchronous Offloading:** Exploits PS2's specific unidirectional EE → VIF1 → VU1 → GIF Path 1 geometry pipeline; not directly transferable to unified-shader GPUs (Xbox 360/Switch).
- **VIF `UNPACK` Dynamic Recompilation:** Compiling PS2's `STCYCL`/`CL`/`WL` skipping and `V4_5`/`V3_8` unpacking into SSE/AVX2 kernels is specific to VIF hardware.
- **GS Texture Shuffle / Channel-Shuffle & CLUT-Draw Detection:** Detecting PS2-specific tricks where games render 32-bit targets and re-read them as 8-bit/16-bit swizzled textures or draw directly into CLUT pages.
- **Static VU Flag-Liveness Pruning (`microVU_Flags`):** Eliminating unused `MAC`/`STATUS`/`CLIP` 4-cycle pipeline updates inside 16 KB VU microprograms.
- **Non-IEEE FPU Fast-Path vs. Clamped-Path Selection:** Allowing per-game selection between native host IEEE-754 floats (fast) and clamped PS2-accurate floats (compatible).
