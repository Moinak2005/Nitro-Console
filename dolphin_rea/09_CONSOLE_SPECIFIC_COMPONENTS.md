# 09 — Console-Specific Components (Category 2 & GC/Wii-Specific Category 3)

Everything in this document is strictly unique to **Nintendo GameCube and Nintendo Wii** and must remain isolated inside Nitro Console's `Nitro.GCWii` hardware profile—loaded **only** when the user launches a GameCube or Wii title.

---

## 1. Category 2 — GameCube & Wii-Specific Hardware & OS Components

### A. Gekko / Broadway PowerPC Extensions (`PowerPC.h`, `Jit_Paired.cpp`, `GPFifo.h`)
- **Paired Singles (PS0/PS1) & Quantized Loads/Stores:** Custom IBM/Nintendo 2-wide float SIMD (`ps_add`, `ps_madd`, `ps_merge00`, `ps_sum0`, `psq_l`/`psq_st`) and 8 Graphics Quantization Registers (`GQR0`–`GQR7`).
- **32-Byte Write Gather Pipe (`GPFifo`):** `WPAR`-mapped burst pipe at `0x0C008000` feeding GX directly.
- **L1 Locked Cache (16 KB @ `0xE0000000`):** Used by games as a DMA-addressable scratchpad (`dcbz_l`).
- **PowerPC BATs & Hashed Page Tables (`MMU.cpp`):** Exact 4/8-entry `IBAT`/`DBAT` and `SR` translation rules.

### B. Flipper / Hollywood GX Graphics Pipeline (`BPMemory`, `XFMemory`, `CPMemory`)
- **16-Stage TEV Combiner:** Exact Nintendo TEV register equations (`D + ((1 - C)*A + C*B)`), indirect texture stages, alpha-compare, Z-textures, and dual-source blending quirks.
- **2 MB Embedded Framebuffer (EFB) & XFB:** Direct CPU EFB pixel/depth peeks & pokes, EFB-to-Texture and EFB-to-XFB copies, and hardware **Bounding Box (`BoundingBox`)** occlusion counters.
- **GX Tiled Texture Formats:** `I4`, `I8`, `IA4`, `IA8`, `RGB565`, `RGB5A3`, `RGBA8`, `CMPR` (S3TC), and `C4`/`C8`/`C14X2` paletted tiles.

### C. Macronix 16-Bit Audio DSP (`Core/DSP/`, `DSPHLE/`, `DSPLLE/`)
- **Custom Harvard 16-Bit DSP (81 MHz):** Unique ISA, 40-bit accumulators, `DSPAccelerator` ADPCM hardware decoder, 16 MB GameCube ARAM DMA, and Nintendo's standard `AX` / `Zelda` / `Card` / `GBA` HLE audio microcodes plus LLE DSP JIT fallback.

### D. Flipper/Hollywood Peripherals & Wii Starlet IOS (`Core/HW/`, `Core/IOS/`)
- **Hardware Registers:** `PI`, `VI` (half-line NTSC/PAL/480p scanout), `MI`, `AI`, `DI` (optical drive timing), `EXI` (GC Memory Cards, IPL/RTC/SRAM, BBA), `SI` (4× GC controllers, GBA link).
- **Wii Starlet ARM926EJ-S IOS Kernel (`Core/IOS/`):** `WII_IPC` protocol (`IPC_CMD_OPEN`..`IOCTLV`), `/dev/fs` (Wii NAND), `/dev/es`, `/dev/di`, `/dev/usb/oh0`/`oh1`, Bluetooth **Wiimote** protocol (IR camera, accelerometer, MotionPlus, Nunchuk, Classic Controller), `/dev/sdio`, `/dev/stm`.
- **Media Formats:** GameCube `GCM`/`ISO`, Wii `ISO`/`WBFS`, and Dolphin's open `RVZ`/`WIA` lossless compressed disc formats (`Source/Core/DiscIO/`).

---

## 2. GC/Wii-Specific Category 3 — Console-Bound Optimizations

1. **GX TEV UberShader Interpreter (`UberShaderPixel.cpp`):** A GX-specific GPU interpreter executing all 16 TEV combiner stages and indirect texture lookups inside a single shader loop to eliminate TEV pipeline-compile stutter.
2. **Paired-Singles XMM/AVX Lowering (`Jit_Paired.cpp`):** Maps `ps0`/`ps1` directly to 128-bit XMM double-precision lanes (preserving PowerPC's exact single-precision-rounded-in-double semantics).
3. **SIMD GX Texture Deswizzling (`TextureDecoder_x64.cpp`, `TextureConverterShaderGen.cpp`):** AVX2/SSE and GPU compute shaders specifically tailored to Flipper/Hollywood's 4×4 and 8×4 morton-tiled texture blocks.
4. **CPU Frustum/Bounding-Box Acceleration (`CPUCull.cpp`, `BoundingBox.cpp`):** Accelerates GX bounding-box readbacks using GPU SSBO atomics without full pipeline stalls.
5. **Dual-Mode DSP (Fast `DSPHLE` Default + Cycle-Accurate `DSPLLE` JIT):** Runs 95%+ of games at negligible CPU cost via `DSPHLE` while seamlessly switching to `DSPLLE` JIT for custom microcodes.
